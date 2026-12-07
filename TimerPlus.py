from olexFunctions import OlexFunctions
OV = OlexFunctions()

import os
import sys
import olex
import olx
import olex_gui

import time
import uuid
import re
import html as html_lib
from datetime import datetime
try:
  from RunPrg import RunRefinementPrg, LM
except Exception:
  RunRefinementPrg = None
  LM = None


instance_path = OV.DataDir()

try:
  from_outside = False
  p_path = os.path.dirname(os.path.abspath(__file__))
except:
  from_outside = True
  p_path = os.path.dirname(os.path.abspath("__file__"))

l = open(os.sep.join([p_path, 'def.txt'])).readlines()
d = {}
for line in l:
  line = line.strip()
  if not line or line.startswith("#"):
    continue
  d[line.split("=")[0].strip()] = line.split("=")[1].strip()

p_name = d['p_name']
p_htm = d['p_htm']
p_img = eval(d['p_img'])
p_scope = d['p_scope']

OV.SetVar('TimerPlus_plugin_path', p_path)

from PluginTools import PluginTools as PT

class TimerPlus(PT):

  def __init__(self):
    super(TimerPlus, self).__init__()
    self.p_name = p_name
    self.p_path = p_path
    self.p_scope = p_scope
    self.p_htm = p_htm
    self.p_img = p_img
    self.deal_with_phil(operation='read')
    # Initialize per-molecule timing system
    self.molecule_timings = self.load_timing_data()
    self._history_search_term = ""  # For filtering in history popup
    self._history_modal_open = False
    self.current_molecule = None
    self.current_start_time = None
    self.current_idle_start = None
    self._last_auto_save = time.time()
    self._save_interval = 60  # Auto-save at most once a minute, not while idle
    self._activity_interval = 10  # Seconds between activity samples; each one writes to the Olex2 log
    self._session_refine_time = 0.0  # refine time accumulated since last save
    self._orig_refine_run = None
    self._registered_refine_listeners = False
    self.sNumPath = None
    self.sNum = None
    self._refresh_interval = None
    self._refresh_active = False
    self._idle_seconds = 0.0
    self._idle_last_update = time.time()
    self._last_activity_time = time.time()
    self._idle_grace = float(OV.GetParam('TimerPlus.idle_grace', 60.0) or 60.0)
    self._last_mouse_pos = None
    self._mouse_sample_initialized = False
    self._activity_tracking_active = False
    
    OV.registerFunction(self.print_formula,True,self.p_name)
    OV.registerFunction(self.get_idle_time,True,self.p_name)
    OV.registerFunction(self.get_work_time,True,self.p_name)
    OV.registerFunction(self.get_total_work_time,True,self.p_name)
    OV.registerFunction(self.get_running_time,True,self.p_name)
    OV.registerFunction(self.get_molecule_name,True,self.p_name)
    OV.registerFunction(self.get_timing_history,True,self.p_name)
    OV.registerFunction(self.get_timing_history_popup,True,self.p_name)
    OV.registerFunction(self.get_filtered_history_popup,True,self.p_name)
    OV.registerFunction(self.filter_history_display,True,self.p_name)
    OV.registerFunction(self.clear_history_filter,True,self.p_name)
    OV.registerFunction(self.show_search_results,True,self.p_name)
    OV.registerFunction(self.update_timing,True,self.p_name)
    OV.registerFunction(self.reset_current_timing,True,self.p_name)
    OV.registerFunction(self.refresh_display,True,self.p_name)
    OV.registerFunction(self.get_session_time,True,self.p_name)
    OV.registerFunction(self.get_refine_time,True,self.p_name)
    OV.registerFunction(self.get_work_time_for_dataset,True,self.p_name)
    OV.registerFunction(self.update_timer_vars,True,self.p_name)
    OV.registerFunction(self._tick,True,self.p_name)
    OV.registerFunction(self._track_mouse_activity,True,self.p_name)
    OV.registerFunction(self._retry_nospher,True,self.p_name)
    OV.registerFunction(self.getPublicationContact, True, self.p_name)
    OV.registerFunction(self.show_history, True, self.p_name)
    OV.registerFunction(self.get_person_items, True, self.p_name)
    OV.registerFunction(self.get_user_items, True, self.p_name)
    OV.registerFunction(self.set_user, True, self.p_name)
    OV.registerFunction(self.set_person_filter, True, self.p_name)
    OV.registerFunction(self._reopen_history, True, self.p_name)
    OV.registerFunction(self.get_person_filter, True, self.p_name)
    OV.registerFunction(self.edit_history, True, self.p_name)
    OV.registerFunction(self.get_timing_edit_form, True, self.p_name)
    OV.registerFunction(self.update_history, True, self.p_name)
    OV.registerFunction(self.edit_history_for, True, self.p_name)
    OV.registerFunction(self.update_history_from_popup, True, self.p_name)
    OV.registerFunction(self.set_timing_edit_enabled, True, self.p_name)
    OV.registerFunction(self.set_edit_work, True, self.p_name)
    OV.registerFunction(self._prefill_edit_popup, True, self.p_name)
    OV.registerFunction(self.warning_colour, True, self.p_name)
    OV.registerFunction(self.muted_colour, True, self.p_name)
    OV.registerFunction(self.set_time_resolution, True, self.p_name)
    OV.registerFunction(self.open_molecule, True, self.p_name)
    OV.registerFunction(self.open_molecule_from_history, True, self.p_name)
    OV.registerFunction(self.open_molecule_from_search_results, True, self.p_name)
    OV.registerFunction(self._open_molecule_after_search_results, True, self.p_name)
    OV.registerFunction(self._show_search_results_after_history, True, self.p_name)
    OV.registerFunction(self._show_edit_after_history, True, self.p_name)
    OV.registerFunction(self.import_legacy_timings, True, self.p_name)
    OV.registerFunction(self.import_legacy_timings_overwrite, True, self.p_name)
    if not from_outside:
      self.setup_gui()
    # END Generated =======================================

    # Auto-start: begin session timer immediately on GUI launch
    self.session_start_time = time.time()

    # Auto-start: register callback so timer starts whenever a structure is opened
    self._register_file_listener()

    # Refine timing: wrap RunRefinementPrg.run to capture time directly
    self._register_refine_timing()

    # Auto-start: initialise timing for any structure already loaded at startup
    self.check_and_switch_molecule()

    # Initialise display variables so the HTML panel never shows missing-var errors
    for _var in ('TIMER_MOL', 'TIMER_WORK', 'TIMER_TOTAL_WORK', 'TIMER_REFINE', 'TIMER_IDLE', 'TIMER_RUN', 'TIMER_WFN', 'TIMER_TOTAL_WFN', 'TIMER_USER', 'TIMER_COMMENT'):
      OV.SetVar(_var, '')
    self.update_timer_vars()
    self._start_activity_tracking()

  # _patch_multiple_dataset removed — optional GUI badge feature disabled

  # Columns of the timerplus table, in order; 'name' is the primary key.
  _DB_FIELDS = ('uuid', 'sNum', 'base_sNum', 'sNumPath', 'filepath', 'data_block',
                'total_work_time', 'total_idle_time', 'total_refine_time', 'total_run_time',
                'last_updated', 'comment', 'manually_edited_times', 'last_nospher_mtime')
  _DB_REAL = ('total_work_time', 'total_idle_time', 'total_refine_time', 'total_run_time',
              'last_nospher_mtime')
  _DB_USER = ('id', 'displayname', 'email', 'affiliationid', 'source')

  _DB_COLS = ('name',) + _DB_FIELDS + tuple('user_' + f for f in _DB_USER)

  def _db(self):
    """Connection to the Olex2 user database (shared with persons etc.),
    with the timerplus table created if needed."""
    import userDictionaries
    conn = userDictionaries.DBConnection().conn
    if not getattr(TimerPlus, '_db_table_ready', False):
      cols = ['name TEXT PRIMARY KEY']
      for f in self._DB_FIELDS:
        cols.append('%s %s' % (f, 'REAL' if f in self._DB_REAL else 'TEXT'))
      for f in self._DB_USER:
        cols.append('user_%s TEXT' % f)
      conn.execute("CREATE TABLE IF NOT EXISTS timerplus (%s)" % ', '.join(cols))
      conn.execute("""CREATE TABLE IF NOT EXISTS timerplus_person (
        person_key TEXT NOT NULL, name TEXT NOT NULL, person_id TEXT, displayname TEXT,
        work REAL DEFAULT 0, idle REAL DEFAULT 0, refine REAL DEFAULT 0, run REAL DEFAULT 0,
        last_updated TEXT, PRIMARY KEY (person_key, name))""")
      self._seed_person_table(conn)
      conn.commit()
      TimerPlus._db_table_ready = True
    return conn

  def _seed_person_table(self, conn):
    """Seed per-person times from the per-structure records while the person table is empty."""
    if not conn.execute("SELECT 1 FROM timerplus_person LIMIT 1").fetchone():
      conn.execute("""INSERT OR IGNORE INTO timerplus_person
        SELECT COALESCE(NULLIF(user_id, ''), NULLIF(user_displayname, ''), 'Unknown'), name,
               user_id, user_displayname, total_work_time, total_idle_time,
               total_refine_time, total_run_time, last_updated FROM timerplus""")

  def _add_person_time(self, mol_name, user, work, idle, refine, run):
    """Add a time increment to the person who did the work on a structure."""
    user = user or {}
    pid = user.get('id')
    pid = None if pid in (None, '') else str(pid)
    dname = user.get('displayname') or None
    key = pid or dname or 'Unknown'
    conn = self._db()
    conn.execute("""INSERT INTO timerplus_person
      (person_key, name, person_id, displayname, work, idle, refine, run, last_updated)
      VALUES (?,?,?,?,?,?,?,?,?)
      ON CONFLICT(person_key, name) DO UPDATE SET
        work = work + excluded.work, idle = idle + excluded.idle,
        refine = refine + excluded.refine, run = run + excluded.run,
        displayname = COALESCE(excluded.displayname, displayname),
        last_updated = excluded.last_updated""",
      (key, mol_name, pid, dname, work, idle, refine, run, time.strftime('%Y-%m-%d %H:%M:%S')))
    conn.commit()

  def get_person_items(self):
    """Combo items 'name<-key;...' for the persons popup, first entry = everyone."""
    items = ['All persons<-']
    try:
      rows = self._db().execute("""
        SELECT t.person_key, COALESCE(NULLIF(TRIM(COALESCE(p.firstname,'') || ' ' || COALESCE(p.lastname,'')), ''),
                                      MAX(t.displayname), t.person_key)
        FROM timerplus_person t LEFT JOIN person p ON CAST(t.person_id AS INTEGER) = p.id
        GROUP BY t.person_key ORDER BY 2 COLLATE NOCASE""").fetchall()
      for key, who in rows:
        items.append('%s<-%s' % (str(who).replace(';', ',').replace('<-', ' '), str(key).replace(';', ',')))
    except Exception as e:
      print("TimerPlus: could not list persons: %s" % e)
    return ';'.join(items)

  def get_user_items(self):
    """Combo items for choosing the user timing is recorded for."""
    items = ['Publication contact<-']
    try:
      import userDictionaries
      people = userDictionaries.Persons().getListPeople(edit=False)
      if people:
        items.append(people)
    except Exception as e:
      print("TimerPlus: could not list users: %s" % e)
    return ';'.join(items)

  def set_user(self, person_id=''):
    """Select the user ('' = publication contact) and switch the timing entry."""
    OV.SetParam('TimerPlus.user', self._resolve_combo_value(person_id, self.get_user_items()))
    try:
      self.check_and_switch_molecule()
      ui = self._get_user_info()
      rec = self.molecule_timings.get(self.current_molecule)
      if rec is not None and (ui.get('displayname') or ui.get('id')) \
          and not (rec.get('user') or {}).get('id') and (rec.get('total_run_time') or 0) < 1:
        rec['user'] = ui
      self.update_timer_vars()
    except Exception as e:
      print("TimerPlus: could not switch user: %s" % e)

  def set_person_filter(self, person_key=''):
    """Filter the history popup to one person ('' = everyone) and reopen it."""
    self._person_filter = self._resolve_person_key(person_key)
    try:
      olx.html.Update('TimerPlus_history')
      return
    except Exception:
      pass
    if OV.IsPopup('TimerPlus_history'):
      OV.EndModal('TimerPlus_history', 0)
    olx.Schedule(1, "spy.TimerPlus._reopen_history()")

  def _resolve_combo_value(self, value, items, default=''):
    """Map an editable combo's value to an item key ('label<-key;...').
    Accepts the key itself or a typed label (any case); unknown -> default."""
    value = str(value or '').strip()
    if not value:
      return default
    by_label = {}
    for item in str(items or '').split(';'):
      label, sep, key = item.partition('<-')
      if not sep:
        key = label
      if value == key:
        return key
      by_label[label.strip().lower()] = key
    return by_label.get(value.lower(), default)

  def set_time_resolution(self, value='minute'):
    """Set the display resolution from the (editable) combo."""
    res = self._resolve_combo_value(value, 'Minute<-minute;Second<-second', 'minute')
    OV.SetParam('TimerPlus.time_resolution', res)

  def _resolve_person_key(self, value):
    """Map a combo value to a person key. The combo is editable (so it can
    follow the skin colours), so a typed display name is accepted too;
    anything unknown falls back to everyone."""
    value = str(value or '').strip()
    if not value or value.lower() == 'all persons':
      return ''
    by_name = {}
    for item in self.get_person_items().split(';')[1:]:
      name, _, key = item.partition('<-')
      if value == key:
        return key
      by_name[name.strip().lower()] = key
    return by_name.get(value.lower(), '')

  def get_person_filter(self):
    return getattr(self, '_person_filter', '')

  def _reopen_history(self):
    if self._history_modal_open:
      olx.Schedule(1, "spy.TimerPlus._reopen_history()")
      return
    self.show_history()

  def _rec_to_row(self, name, rec):
    user = rec.get('user') or {}
    row = [name]
    for f in self._DB_FIELDS:
      v = rec.get(f)
      row.append(None if v is None else (float(v) if f in self._DB_REAL else str(v)))
    for f in self._DB_USER:
      v = user.get(f)
      row.append(None if v is None else str(v))
    return tuple(row)

  def _row_to_rec(self, row):
    rec = {}
    n = len(self._DB_FIELDS)
    for f, v in zip(self._DB_FIELDS, row[1:1 + n]):
      if v is None:
        continue
      if f == 'data_block':
        try:
          v = int(v)
        except Exception:
          continue
      elif f == 'manually_edited_times':
        v = str(v) in ('True', '1')
      rec[f] = v
    user = {f: v for f, v in zip(self._DB_USER, row[1 + n:1 + n + len(self._DB_USER)]) if v is not None}
    if 'affiliationid' in user:
      try:
        user['affiliationid'] = int(user['affiliationid'])
      except Exception:
        pass
    if 'id' in user:
      try:
        user['id'] = int(user['id'])
      except Exception:
        pass
    rec['user'] = user
    for f in ('total_work_time', 'total_idle_time', 'total_refine_time', 'total_run_time'):
      rec.setdefault(f, 0.0)
    return rec

  def load_timing_data(self):
    """Load timing history from the Olex2 database."""
    try:
      conn = self._db()
      rows = conn.execute("SELECT %s FROM timerplus" % ', '.join(self._DB_COLS)).fetchall()
      self._db_rows = {r[0]: tuple(r) for r in rows}
      return {r[0]: self._row_to_rec(r) for r in rows}
    except Exception as e:
      print("TimerPlus: could not load timing data from the database: %s" % e)
      return {}

  def _save_to_db(self, timings):
    """Write changed records to the database and remove deleted/renamed ones."""
    conn = self._db()
    cached = self.__dict__.setdefault('_db_rows', {})
    sql = "INSERT OR REPLACE INTO timerplus (%s) VALUES (%s)" % (
      ', '.join(self._DB_COLS), ','.join('?' * len(self._DB_COLS)))
    changed = False
    for name, rec in timings.items():
      row = self._rec_to_row(name, rec)
      if cached.get(name) != row:
        conn.execute(sql, row)
        cached[name] = row
        changed = True
    for name in [n for n in cached if n not in timings]:
      conn.execute("DELETE FROM timerplus WHERE name = ?", (name,))
      del cached[name]
      changed = True
    if changed:
      conn.commit()

  def _get_user_info(self):
    """Resolve publication contact using: GUI control → params → DB.

    Returns dict: {'id', 'displayname', 'email', 'affiliationid'}.
    Prefer the first non-empty source. No OS fallback.
    """
    info = {'id': None, 'displayname': None, 'email': None, 'affiliationid': None}

    # Helper to attempt resolving a literal value via persons DB
    def _resolve_via_db(val, persons):
      if not val:
        return None
      # Try person lookup by arbitrary value
      try:
        pid = None
        try:
          pid = persons.findPersonId(val)
        except Exception:
          pass
        if not pid:
          try:
            pid = int(val)
          except Exception:
            pid = None
        if pid:
          try:
            p = persons.get_person(pid)
            if p:
              return {
                'id': getattr(p, 'id', None),
                'displayname': p.get_display_name() if hasattr(p, 'get_display_name') else None,
                'email': getattr(p, 'email', None),
                'affiliationid': getattr(p, 'affiliationid', None)
              }
          except Exception:
            return None
      except Exception:
        return None
      return None

    # Try GUI control first (live value shown in Report->Publications)
    try:
      ctrl_val = str(OV.GetParam('TimerPlus.user', '') or '').strip() or self.read_publication_contact_control()
      if ctrl_val:
        # Try DB resolution if available
        try:
          import userDictionaries
          if getattr(userDictionaries, 'persons', None) is None:
            try:
              userDictionaries.init_userDictionaries()
            except Exception:
              try:
                userDictionaries.DBConnection()
              except Exception:
                pass
          persons = userDictionaries.persons
        except Exception:
          persons = None

        if persons:
          resolved = _resolve_via_db(ctrl_val, persons)
          if resolved:
            return resolved
    except Exception:
      pass


    # Attempt to access DB-backed persons API once
    persons = None
    try:
      import userDictionaries
      if getattr(userDictionaries, 'persons', None) is None:
        try:
          userDictionaries.init_userDictionaries()
        except Exception:
          try:
            userDictionaries.DBConnection()
          except Exception:
            pass
      persons = userDictionaries.persons
    except Exception:
      persons = None

    # No parameter fallbacks remain; nothing more to resolve here

    return info

  def _get_current_user_display(self):
    """Return a short display name for the current GUI publication contact, or empty string."""
    try:
      ui = self._get_user_info()
      if ui and ui.get('displayname'):
        return str(ui.get('displayname'))
      # Do not fallback to raw GUI control strings here
    except Exception:
      pass
    return ''

  def _sanitize_for_filename(self, name):
    """Return a filesystem-safe version of name for use in filenames."""
    try:
      s = str(name)
      # Replace path separators and problematic chars
      for ch in ('/', '\\', ':', '*', '?', '"', '<', '>', '|'):
        s = s.replace(ch, '_')
      s = re.sub(r'\s+', '_', s).strip('_')
      if not s:
        s = 'unnamed'
      return s
    except Exception:
      return 'unnamed'
  
  def save_timing_data(self, molecules=None):
    """
    Save the timing history to the timerplus table of the Olex2 database.
    Only changed records are written. `molecules` is kept for compatibility.
    """
    try:
      if self.current_molecule in self.molecule_timings:
        self._ensure_user_info(self.current_molecule, self.molecule_timings[self.current_molecule])
    except Exception as e:
      print("TimerPlus: could not resolve user info: %s" % e)

    try:
      self._save_to_db(self.molecule_timings)
    except Exception as e:
      print("Error saving timing data: %s" % str(e))

  # ------------------------------------------------------------------
  # Legacy import: per-structure <name>_timer.json files of older versions
  # ------------------------------------------------------------------

  def _legacy_json_files(self, path):
    """The legacy timing files at `path`: the file itself, or every
    *_timer.json below a folder."""
    if os.path.isfile(path):
      return [path]
    found = []
    for root, _dirs, files in os.walk(path):
      for fn in files:
        if fn.lower().endswith('_timer.json'):
          found.append(os.path.join(root, fn))
    return sorted(found)

  def _legacy_to_rec(self, data, fn):
    """Return (key, record) for one legacy JSON dict, or (None, None)."""
    if not isinstance(data, dict) or 'total_run_time' not in data:
      return None, None
    stem = os.path.splitext(os.path.basename(fn))[0]
    if stem.lower().endswith('_timer'):
      stem = stem[:-len('_timer')]
    base = str(data.get('base_sNum') or data.get('sNum') or data.get('name') or stem).strip()
    if not base:
      return None, None
    user = {}
    for f in self._DB_USER:
      v = (data.get('user') or {}).get(f)
      if v not in (None, ''):
        user[f] = v
    user.setdefault('source', 'legacy_json')
    # Same key as check_and_switch_molecule: "<structure> [<user>]"
    key = str(data.get('name') or base).strip()
    dname = user.get('displayname')
    if dname and not key.endswith('[%s]' % dname):
      key = '%s [%s]' % (base, dname)
    rec = {'user': user, 'base_sNum': base}
    for f in self._DB_FIELDS:
      v = data.get(f)
      if v is None or f == 'base_sNum':
        continue
      if f in self._DB_REAL:
        try:
          v = float(v)
        except Exception:
          continue
      elif f == 'manually_edited_times':
        v = v in (True, 'True', 'true', 1, '1')
      rec[f] = v
    if not rec.get('sNumPath') and data.get('folder'):
      rec['sNumPath'] = data['folder']
    for f in ('total_work_time', 'total_idle_time', 'total_refine_time', 'total_run_time'):
      rec.setdefault(f, 0.0)
    rec.setdefault('uuid', str(uuid.uuid4()))
    rec.setdefault('last_updated', time.strftime('%Y-%m-%d %H:%M:%S'))
    return key, rec

  def import_legacy_timings_overwrite(self, path=''):
    """Legacy import that replaces timings already recorded, after confirmation."""
    confirmed = OV.Alert(
      'Import Legacy Timings (Overwrite)',
      'Structures that already have recorded time will have their timing history '
      'replaced by the values in the legacy *_timer.json files. This cannot be undone. Continue?',
      'YN'
    )
    if not confirmed or 'Y' not in str(confirmed).upper():
      return "Import cancelled"
    return self.import_legacy_timings(path, overwrite='True')

  def import_legacy_timings(self, path='', overwrite='False'):
    """Import timing records from legacy <name>_timer.json files.

    `path` is one JSON file or a folder searched recursively for *_timer.json;
    empty opens a folder chooser. A structure that already has recorded time
    is skipped unless `overwrite` is true. Wave-function times are not
    imported: they are read from the ORCA logs of the structure.
    """
    import json
    path = str(path or '').strip().strip('"')
    if not path:
      try:
        path = olx.ChooseDir('Folder with TimerPlus *_timer.json files', instance_path) or ''
      except Exception:
        path = ''
      if not path:
        return "Import cancelled"
    if not os.path.exists(path):
      print("TimerPlus: %s does not exist" % path)
      return "Path not found"
    overwrite = str(overwrite).strip().lower() in ('true', '1', 'yes')

    # Close the running session first so its time is not lost or overwritten
    if self.current_molecule and self.current_molecule != "No structure loaded":
      self.save_current_molecule_timing(reset_idle=False)

    imported, replaced, skipped, failed = [], [], [], []
    conn = self._db()
    for fn in self._legacy_json_files(path):
      try:
        with open(fn, 'r', encoding='utf-8') as f:
          key, rec = self._legacy_to_rec(json.load(f), fn)
        if key is None:
          failed.append(fn)
          continue
        old = self.molecule_timings.get(key)
        has_time = old is not None and (old.get('total_run_time') or 0) >= 1
        if has_time and not overwrite:
          skipped.append(key)
          continue
        if old is not None:
          rec['uuid'] = old.get('uuid') or rec['uuid']
          conn.execute("DELETE FROM timerplus_person WHERE name = ?", (key,))
        self.molecule_timings[key] = rec
        self._add_person_time(key, rec['user'], rec['total_work_time'], rec['total_idle_time'],
                              rec['total_refine_time'], rec['total_run_time'])
        (replaced if has_time else imported).append(key)
      except Exception as e:
        print("TimerPlus: could not import %s: %s" % (fn, e))
        failed.append(fn)

    if imported or replaced:
      # The running session was saved above, so it continues from the imported totals
      self.save_timing_data()
      self.update_timer_vars()
      try:
        olx.html.Update()
      except Exception:
        pass
    msg = "TimerPlus legacy import: %d imported, %d replaced, %d skipped (already recorded), %d failed" % (
      len(imported), len(replaced), len(skipped), len(failed))
    print(msg)
    for name in skipped:
      print("  skipped: %s (use overwrite=True to replace)" % name)
    for fn in failed:
      print("  failed: %s" % fn)
    return msg

  def _ensure_user_info(self, mol_name, mol_data):
    """Fill in the user of the current molecule if it is still missing."""
    if mol_data.get('user') and mol_data.get('user', {}).get('displayname'):
      return
    if mol_name != self.current_molecule:
      return
    if (mol_data.get('total_run_time') or 0) >= 1:
      return  # existing nameless structure: do not assign the selected user
    ui = self._get_user_info()
    if ui and (ui.get('displayname') or ui.get('id')):
      mol_data['user'] = ui



  # ------------------------------------------------------------------
  # Auto-start helpers
  # ------------------------------------------------------------------

  def _register_file_listener(self):
    """Register onto olx.FileChangeListeners so the timer auto-starts
    whenever a structure is opened in Olex2."""
    try:
      if not hasattr(olx, 'FileChangeListeners'):
        olx.FileChangeListeners = []
      if self._on_file_changed not in olx.FileChangeListeners:
        olx.FileChangeListeners.append(self._on_file_changed)
    except Exception as e:
      pass

  def _on_file_changed(self, filetype):
    """Called automatically by Olex2 whenever a structure is opened."""
    try:
      self.check_and_switch_molecule()
      self.update_timer_vars(push_controls=True)
      # Redraw once Olex2 has written its own '... is loaded' message, so
      # that the work time shows in the notification bar straight away.
      olx.Schedule(2, "spy.TimerPlus.refresh_display()")
    except Exception as e:
      print("TimerPlus: could not handle the opened structure: %s" % e)

  def _register_refine_timing(self):
    """Wrap RunRefinementPrg.run so refinement time is captured synchronously.
    Refinement blocks the main thread, so polling cannot work — only a wrap does."""
    # Prefer using RunPrg.ListenerManager (LM) start/end callbacks if available
    if RunRefinementPrg is None or LM is None:
      return
    try:
      LM.register_listener(self._on_refine_start, "onStart")
      LM.register_listener(self._on_refine_end, "onEnd")
      self._registered_refine_listeners = True
    except Exception as e:
      pass

  def _on_refine_start(self, caller):
    """Listener called by RunPrg when a run/refine starts."""
    try:
      self._refine_start_time = time.time()
      self._refine_active = True
      # Keep idle clock timestamp current so no gap is counted on resume
      self._idle_last_update = time.time()
    except Exception:
      pass

  def _on_refine_end(self, caller):
    """Listener called by RunPrg when a run/refine ends."""
    try:
      start = getattr(self, '_refine_start_time', None)
      if start is not None:
        elapsed = max(0.0, time.time() - start)
      else:
        elapsed = 0.0
      self._session_refine_time += elapsed
      self._refine_active = False
      # Advance the idle clock baseline so the refine period is not counted as
      # idle, and give the user the full grace period to look at the result
      self._idle_last_update = self._last_activity_time = time.time()
      olx.Schedule(3, "spy.TimerPlus.refresh_display()")  # Update display immediately after refine ends
      # After a refine ends, attempt to parse NoSpher output.
      # Schedule a retry 4 s later so the file has time to be fully written.
      try:
        pass
        olx.Schedule(4, "spy.TimerPlus._retry_nospher()")
      except Exception as e:
        pass
        try:
          self._scan_and_apply_nospher()
        except Exception as e2:
          pass
    except Exception:
      pass

  def _unregister_refine_timing(self):
    """Unregister listeners registered with RunPrg.LM."""
    try:
      if LM is not None and self._registered_refine_listeners:
        try:
          LM.unregister_listener(self._on_refine_start, "onStart")
        except Exception:
          pass
        try:
          LM.unregister_listener(self._on_refine_end, "onEnd")
        except Exception:
          pass
        self._registered_refine_listeners = False
    except Exception:
      pass

  # def _start_refresh_timer(self):
  #   """Schedule recurring display refresh using olx.Schedule. CURRENTLY INACTIVE"""
  #   try:
  #     interval = int(OV.GetParam('TimerPlus.refresh_interval', 30))
  #   except Exception:
  #     interval = 30
  #   if interval <= 0:
  #     self._stop_refresh_timer()
  #     return
  #   self._refresh_interval = interval
  #   self._refresh_active = True
  #   olx.Schedule(interval, "spy.TimerPlus._tick()")

  def _tick(self):
    """Called by olx.Schedule"""
    if not self._refresh_active:
      return
    try:
      # Idle is now plugin-side, so scheduled control updates are safe again.
      self._sample_pointer_activity()
      self.check_and_switch_molecule()
      self.update_timer_vars(push_controls=True)
      self._post_work_time_notification()
      try:
        olx.html.Update()
      except Exception:
        pass
    except Exception:
      pass
    # if self._refresh_active and self._refresh_interval and self._refresh_interval > 0:
    #   olx.Schedule(self._refresh_interval, "spy.TimerPlus._tick()")

  def _start_activity_tracking(self):
    """Start periodic activity sampling without refreshing the timer GUI."""
    self._activity_tracking_active = True
    self._sample_pointer_activity()
    self._schedule_activity_sample()

  def _schedule_activity_sample(self):
    if not self._activity_tracking_active:
      return
    try:
      olx.Schedule(self._activity_interval, "spy.TimerPlus._track_mouse_activity()")
    except Exception as e:
      self._activity_tracking_active = False
      print("TimerPlus: could not schedule mouse activity tracking: %s" % e)

  def _track_mouse_activity(self):
    """Sample user activity and maintain timing, without updating the GUI."""
    if not self._activity_tracking_active:
      return
    try:
      self._sample_pointer_activity()
      self.check_and_switch_molecule()
    except Exception as e:
      print("TimerPlus: mouse activity tracking failed: %s" % e)
    self._schedule_activity_sample()

  _work_note_re = re.compile(r'(?:\s*\|\s*)?(?:Model|Work): (?:\d+(?::\d+)+|(?:\d+h)?(?:\d+min)?(?:\d+s)?)')

  def _format_duration(self, seconds):
    """'3h23min' (or '3h23min05s' at 'second' resolution), so that it reads
    as a time; leading zero units are left out ('14min', '0min')."""
    seconds = int(seconds)
    h, m, sec = seconds // 3600, seconds % 3600 // 60, seconds % 60
    s = '%dh' % h if h else ''
    if str(OV.GetParam('TimerPlus.time_resolution', 'minute')).lower() == 'second':
      if h or m:
        s += '%02dmin' % m if h else '%dmin' % m
        return s + '%02ds' % sec
      return '%ds' % sec
    return s + ('%02dmin' % m if h else '%dmin' % m)

  def _post_work_time_notification(self):
    """Show the current molecule's total work time in Olex2's notification
    bar at the top of the screen. The bar is shared (refinement results,
    "... is loaded"), so the work time is appended to whatever message is
    showing ("... | Work: 01:23") and only that part is replaced on later
    updates. The caller updates the HTML."""
    try:
      cur = OV.GetVar('GuiNotification', '') or ''
      # stored as "<font color=..>text;bg;fg </font>" -- text before the first ';'
      cut = cur.find(';')
      if cut < 0:
        cut = cur.rfind('</font>')
      if cut < 0:
        cut = len(cur)
      head = self._work_note_re.sub('', cur[:cut])
      tail = cur[cut:]
      note = ''
      if (OV.GetParam('TimerPlus.notify_work_time', True)
          and self.current_molecule and self.current_molecule != "No structure loaded"):
        note = 'Work: %s' % self._format_duration(self.get_total_work_time())
        if re.sub(r'<[^>]*>', '', head).strip():
          note = ' | ' + note
      if not cur:
        new = '<font color=%s>%s </font>' % (OV.GetVar('gui.grey', '#888888'), note) if note else ''
      else:
        new = head + note + tail
      if new != cur:
        OV.SetVar('GuiNotification', new)
    except Exception as e:
      print("TimerPlus: could not update the notification: %s" % e)

  def _stop_refresh_timer(self):
    self._refresh_active = False

  def _reset_idle_tracking(self, reset_gui=False):
    """Reset plugin-side idle accumulation and optionally reset Olex idle counter."""
    now = time.time()
    self._idle_seconds = 0.0
    self._idle_last_update = now
    self._last_activity_time = now
    self._last_mouse_pos = None
    self._mouse_sample_initialized = False
    self._sample_pointer_activity()
    if reset_gui:
      try:
        olex_gui.ResetIdleTime()
      except Exception:
        pass

  def _sample_pointer_activity(self):
    """Add to the idle time whatever part of the time since the last sample
    came more than `idle_grace` seconds after the last user activity."""
    try:
      now = time.time()
      activity = self._latest_activity(now)
      if not self._mouse_sample_initialized:
        self._mouse_sample_initialized = True
        self._idle_last_update = now
        return

      idle_start = max(self._idle_last_update, self._last_activity_time + self._idle_grace)
      idle_end = now
      if activity is not None and activity > self._last_activity_time:
        self._last_activity_time = idle_end = activity
      # Do not count idle while refinement is running. A run that started
      # but never reported its end (e.g. a solution that stopped early) must
      # not switch idle counting off for good: such a flag is stale after 30 min.
      refining = getattr(self, '_refine_active', False)
      if refining and now - (getattr(self, '_refine_start_time', None) or now) > 1800:
        self._refine_active = refining = False
      if not refining:
        self._idle_seconds += max(0.0, idle_end - idle_start)
      self._idle_last_update = now
    except Exception as e:
      print("TimerPlus: could not sample user activity: %s" % e)

  def _latest_activity(self, now):
    """Time of the latest user input, or None if there is nothing to go by.
    Input in another program (e.g. one on top of a maximised Olex2) is not
    work on this structure."""
    if not self._olex2_is_foreground():
      self._last_mouse_pos = None
      return None
    input_time = self._last_input_time()
    if input_time is not None:
      return min(input_time, now)
    pos = self._pointer_pos_in_main_window()
    moved = pos is not None and self._last_mouse_pos is not None and pos != self._last_mouse_pos
    self._last_mouse_pos = pos
    return now if moved else None

  def _last_input_time(self):
    """time.time() of the last keyboard or mouse input to any program, so
    that nothing between two samples is missed. Windows only, else None."""
    if sys.platform != 'win32':
      return None
    try:
      import ctypes
      from ctypes import wintypes
      class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.UINT), ('dwTime', wintypes.DWORD)]
      info = LASTINPUTINFO()
      info.cbSize = ctypes.sizeof(info)
      if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        raise ctypes.WinError()
      # both count milliseconds in 32 bits, and wrap around after 49.7 days
      ticks = (ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF
      return time.time() - ticks / 1000.0
    except Exception as e:
      if not getattr(self, '_last_input_error_reported', False):
        self._last_input_error_reported = True
        print("TimerPlus: cannot read the last input time, using mouse movement: %s" % e)
      return None

  def _autosave_due(self):
    """False while idle: nothing but idle time is accumulating, which is
    saved with the next real save, so an unattended Olex2 writes no files."""
    return (getattr(self, '_refine_active', False)
      or time.time() - self._last_activity_time < self._idle_grace)

  def _pointer_pos_in_main_window(self):
    """(x, y) of the pointer if it is inside the Olex2 main window, else None."""
    x = int(olx.GetMouseX())
    y = int(olx.GetMouseY())

    # Count activity while the pointer is anywhere inside the Olex2 window
    # (GUI panel, console, molecule) -- not only over the molecule, which
    # left almost all real work counted as idle.
    ws = [int(v) for v in olx.GetWindowSize('main').split(',')]
    if len(ws) >= 4:
      x0, y0, w, h = ws[0], ws[1], ws[2], ws[3]
      inside_local = (0 <= x < w) and (0 <= y < h)
      inside_absolute = (x0 <= x < (x0 + w)) and (y0 <= y < (y0 + h))
      if not (inside_local or inside_absolute):
        return None
    return (x, y)

  def _olex2_is_foreground(self):
    """True if the active (foreground) window belongs to Olex2 -- main
    window or one of its popups. Windows only; elsewhere always True."""
    if sys.platform != 'win32':
      return True
    try:
      import ctypes
      from ctypes import wintypes
      user32 = ctypes.windll.user32
      pid = wintypes.DWORD()
      user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
      return pid.value == os.getpid()
    except Exception as e:
      if not getattr(self, '_foreground_error_reported', False):
        self._foreground_error_reported = True
        print("TimerPlus: cannot tell whether Olex2 is the active window: %s" % e)
      return True

  def _get_idle_seconds(self):
    """Return idle seconds derived from plugin-tracked activity."""
    self._sample_pointer_activity()
    return self._idle_seconds

  def _get_session_refine_wall_time(self):
    """Return refinement wall time to exclude from the current work interval."""
    return self._session_refine_time + getattr(self, '_nospher_wall_clock', 0.0)

  

  def __del__(self):
    """Restore RunRefinementPrg.run and save timing on unload."""
    self._stop_refresh_timer()
    self._activity_tracking_active = False
    try:
      self.save_current_molecule_timing()
    except:
      pass
    self._unregister_refine_timing()

  def get_session_time(self):
    """Return formatted time since Olex2 (the plugin) was launched."""
    try:
      return self._format_time(time.time() - self.session_start_time)
    except:
      return self._format_time(0)

  def get_refine_time(self):
    """Get accumulated refinement time for current molecule."""
    self.check_and_switch_molecule(do_autosave=False)
    try:
      mol = self.current_molecule
      if not mol or mol == "No structure loaded":
        return 0.0
      saved = self.molecule_timings.get(mol, {}).get('total_refine_time', 0.0)
      return round(float(saved + self._session_refine_time), 1)
    except:
      return 0.0

  # publication/contact helpers removed as requested

  def getCurrentUserName(self):
    try:
      return ''
    except Exception:
      return ''

  def getPublicationContact(self, param_name):
    """Return a display name for the given publication param for GUI inputs.

    Called from GUI as `spy.TimerPlus.getPublicationContact('snum.report.submitter')`.
    Preference: param value -> DB lookup -> literal param -> empty string.
    """
    try:
      if not param_name:
        return ''
      try:
        val = OV.GetParam(param_name, None)
      except Exception:
        val = None
      if not val:
        return ''

      # Try to resolve via userDictionaries persons DB
      try:
        import userDictionaries
        if getattr(userDictionaries, 'persons', None) is None:
          try:
            userDictionaries.init_userDictionaries()
          except Exception:
            try:
              userDictionaries.DBConnection()
            except Exception:
              pass
        persons = userDictionaries.persons
      except Exception:
        persons = None

      if persons:
        try:
          pid = None
          try:
            pid = persons.findPersonId(val)
          except Exception:
            pass
          if not pid:
            try:
              pid = int(val)
            except Exception:
              pid = None
          if pid:
            p = persons.get_person(pid)
            if p:
              return p.get_display_name() if hasattr(p, 'get_display_name') else str(val)
        except Exception:
          pass

      # Fallback: return literal param string
      return str(val)
    except Exception:
      return ''

  def read_publication_contact_control(self):
    """Read Contact Author from Report->Publications GUI control."""
    try:
      # Prefer the CIF-backed GUI value (used in templates): _publ_contact_author_name
      try:
        cif_name = OV.get_cif_item('_publ_contact_author_name', None)
      except Exception:
        cif_name = None
      if cif_name and str(cif_name).strip() and str(cif_name) not in ('', '?', "''"):
        return str(cif_name)

      # Fallback to GUI controls is temporarily disabled during testing.
      # Returning None here ensures only CIF-backed values are used.
      # To re-enable live GUI fallbacks, restore the OV.GetControlValue calls.
      # val = None
      # val2 = None
      pass
    except Exception:
      pass
    return ''

  # ------------------------------------------------------------------

  def check_and_switch_molecule(self, do_autosave=True):
    """Check if molecule has changed and switch timing context"""
    base_mol = self._get_molecule_name_internal()
    # Determine user-scoped key so changing the publication contact creates a new entry
    try:
      user_display = self._get_current_user_display() or ''
    except Exception:
      user_display = ''
    if user_display:
      mol_name = f"{base_mol} [{user_display}]"
    else:
      mol_name = base_mol
    
    # Periodic auto-save
    if do_autosave and time.time() - self._last_auto_save > self._save_interval:
      if (self.current_molecule and self.current_molecule != "No structure loaded"
          and self._autosave_due()):
        self.save_current_molecule_timing(reset_idle=True)
      self._last_auto_save = time.time()
    
    if mol_name != self.current_molecule:
      # Save current molecule timing if exists
      if self.current_molecule and self.current_molecule != "No structure loaded":
        self.save_current_molecule_timing()
      
      # Switch to new molecule
      self.current_molecule = mol_name
      if mol_name != "No structure loaded":
        if mol_name not in self.molecule_timings:
          # New user or new molecule — create fresh entry and attach base sNum
          ui = None
          try:
            ui = self._get_user_info()
          except Exception:
            ui = None
          self.molecule_timings[mol_name] = {
            'total_work_time': 0.0,
            'total_idle_time': 0.0,
            'total_refine_time': 0.0,
            'total_run_time': 0.0,
            'filepath': "",
            'sNum': OV.ModelSrc(),
            'base_sNum': base_mol,
            'user': ui or {},
            'uuid': str(uuid.uuid4()),
            'last_updated': time.strftime('%Y-%m-%d %H:%M:%S')
          }
          self._record_location(self.molecule_timings[mol_name])
          self.save_timing_data()
        else:
          self._record_location(self.molecule_timings[mol_name])
        self.current_start_time = time.time()
        self._session_refine_time = 0.0
        self._reset_idle_tracking(reset_gui=True)
    else:
      # Same molecule, ensure it exists in timings
      if mol_name != "No structure loaded" and mol_name not in self.molecule_timings:
        ui = None
        try:
          ui = self._get_user_info()
        except Exception:
          ui = None
        self.molecule_timings[mol_name] = {
          'total_work_time': 0.0,
          'total_idle_time': 0.0,
          'total_refine_time': 0.0,
          'total_run_time': 0.0,
          'last_updated': time.strftime('%Y-%m-%d %H:%M:%S'),
          'base_sNum': base_mol,
          'user': ui or {}
        }
        self._record_location(self.molecule_timings[mol_name])
        self.save_timing_data()
        if self.current_start_time is None:
          self.current_start_time = time.time()
          self._reset_idle_tracking(reset_gui=True)
  
  def _record_location(self, rec):
    """Store where the molecule that has just become current lives: its
    folder, file and -- for a CIF -- data block, so that the history can
    reopen it. Called on a switch, when Olex2's FilePath() etc. belong to
    this molecule (and before the previous one is saved, which used to give
    a briefly opened structure the folder of the next one)."""
    try:
      rec['sNumPath'] = self.sNumPath
      rec['sNum'] = self.sNum
      rec['filepath'] = OV.FileFull()
      rec.pop('data_block', None)
      if olx.IsFileType('cif') == 'true':
        rec['data_block'] = int(olx.xf.CurrentData())
    except Exception as e:
      print("TimerPlus: could not record the location of the structure: %s" % e)

  def save_current_molecule_timing(self, reset_idle=True):
    """Save timing for current molecule"""
    if not self.current_molecule or self.current_molecule == "No structure loaded":
      return
    
    if self.current_start_time is not None:
      elapsed = time.time() - self.current_start_time
      idle = self._get_idle_seconds()
      # Deduct both the listener-tracked refine time and any NoSpher wall-clock time
      wall_refine = self._get_session_refine_wall_time()
      work = max(0, elapsed - idle - wall_refine)
      
      if self.current_molecule in self.molecule_timings:
        rec0 = self.molecule_timings[self.current_molecule]
        stored_user = rec0.get('user') or {}
        has_owner = bool(stored_user.get('id') or stored_user.get('displayname'))
        # The selected user only owns structures that are new; older nameless ones stay "Unknown"
        is_new = (rec0.get('total_run_time') or 0) < 1 and not has_owner
        self.molecule_timings[self.current_molecule]['total_work_time'] += work
        self.molecule_timings[self.current_molecule]['total_idle_time'] += idle
        self.molecule_timings[self.current_molecule]['total_refine_time'] = (
          self.molecule_timings[self.current_molecule].get('total_refine_time', 0.0) + self._session_refine_time)
        self.molecule_timings[self.current_molecule]['total_run_time'] += elapsed
        self.molecule_timings[self.current_molecule]['last_updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
        self.molecule_timings[self.current_molecule].setdefault('uuid', str(uuid.uuid4()))
        try:
          rec_user = stored_user if has_owner else (self._get_user_info() if is_new else {})
          self._add_person_time(self.current_molecule, rec_user,
                                work, idle, self._session_refine_time, elapsed)
        except Exception as e:
          print("TimerPlus: could not record person time: %s" % e)
        # Attach current user info if available (DB/CIF only; no literal fallbacks)
        try:
          user_info = self._get_user_info() if (is_new or has_owner) else {}
          try:
            if user_info is None:
              user_info = {}
            user_info['source'] = 'db' if user_info.get('displayname') else 'none'
            if not has_owner:
              self.molecule_timings[self.current_molecule]['user'] = user_info
          except Exception:
            pass
        except Exception:
          pass
      self.save_timing_data()
      
      # Reset timers to avoid double-counting
      self.current_start_time = time.time()
      # Only the counter: saving is not user activity, so the time of the last
      # activity stays. Restarting it here kept idle_grace from ever running out.
      if reset_idle:
        self._idle_seconds = 0.0
      self._session_refine_time = 0.0
      self._nospher_wall_clock = 0.0
  
  def _get_molecule_name_internal(self):
    """Internal method to get molecule name"""
    try:
      sNum, sNumPath = get_sNum_and_path()
      if sNum:
        self.sNum = sNum
        self.sNumPath = sNumPath
        name = sNum
        return name if name else "No structure loaded"
      else:
        return "No structure loaded"
    except:
      return "No structure loaded"

  def _find_nospher_files(self):
    """Return a list of candidate NoSpher output files under the current sNumPath."""
    try:
      matches = []
      mol = (self.current_molecule or '').strip()

      # 1) Search the molecule's working directory (sNumPath)
      base = self.sNumPath
      if base and os.path.exists(base):
        for root, dirs, files in os.walk(base):
          for fn in files:
            if 'nospher' in fn.lower() or (mol and mol.lower() in fn.lower() and 'nospher' in fn.lower()):
              matches.append(os.path.join(root, fn))

      # 2) Check the central DataDir 'samples/<mol>/' location (explicit location you provided)
      try:
        samples_dir = os.path.join(instance_path, 'samples', mol)
        if os.path.exists(samples_dir):
          for fn in os.listdir(samples_dir):
            if 'nospher' in fn.lower() or (mol and mol.lower() in fn.lower()):
              matches.append(os.path.join(samples_dir, fn))
      except Exception:
        pass

      # 3) Fallback: search entire DataDir for files mentioning nospher (avoid deep recursion unless needed)
      try:
        data_samples = os.path.join(instance_path, 'samples')
        if os.path.exists(data_samples):
          for root, dirs, files in os.walk(data_samples):
            for fn in files:
              if 'nospher' in fn.lower() or (mol and mol.lower() in fn.lower()):
                matches.append(os.path.join(root, fn))
      except Exception:
        pass

      # Deduplicate and return
      unique = []
      seen = set()
      for p in matches:
        if p not in seen:
          seen.add(p)
          unique.append(p)
      return unique
    except Exception:
      return []

  def _parse_execution_time_from_file(self, filepath):
    """Parse the duration of the most recent refinement from a NoSpher output file."""
    try:
      with open(filepath, 'r', errors='ignore') as f:
        content = f.read(100000)

      ts_pat = r'(\d{4}-\d{2}-\d{2}[\sT]\d{2}:\d{2}:\d{2}(?:\.\d+)?)'
      start_re = re.compile(r'Refinement\s+start\w*\s+at:\s*' + ts_pat, re.I)
      finish_re = re.compile(r'Refinement\s+finish\w*\s+at:\s*' + ts_pat, re.I)

      def _parse_ts(s):
        s = s.strip()
        for fmt in ('%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d %H:%M:%S',
                    '%Y-%m-%dT%H:%M:%S.%f', '%Y-%m-%dT%H:%M:%S'):
          try:
            return datetime.strptime(s, fmt)
          except Exception:
            pass
        return None

      starts = [(m.start(), m.group(1)) for m in start_re.finditer(content)]
      finishes = [(m.start(), m.group(1)) for m in finish_re.finditer(content)]

      # Return only the LAST finish/start pair (most recent refinement)
      for fpos, fstr in reversed(finishes):
        f_dt = _parse_ts(fstr)
        if f_dt is None:
          continue
        for spos, sstr in reversed(starts):
          if spos < fpos:
            s_dt = _parse_ts(sstr)
            if s_dt is not None:
              delta = (f_dt - s_dt).total_seconds()
              if delta >= 0:
                return float(delta)
            break  # tried the closest start, no valid pair
    except Exception as e:
      pass
    return None

  def _get_nospher_refine_time_for_current(self):
    """Find the most recent NoSpher output for the current molecule and parse its execution time."""
    try:
      mol = self.current_molecule
      if not mol or mol == 'No structure loaded':
        return None
      files = self._find_nospher_files()
      if not files:
        return None
      # Score files so that explicit NoSpher outputs (e.g. "mol.NoSpherA2")
      # are preferred over generic history files, then fall back to mtime.
      def score_fp(fp):
        bn = os.path.basename(fp).lower()
        s = 0
        # exact pattern like "<mol>.nospher" (or with suffix) gets highest priority
        if bn.startswith(mol.lower() + '.nospher'):
          s += 20
        # files that contain 'nospher' get moderate priority
        if 'nospher' in bn:
          s += 10
        # if filename mentions molecule anywhere, small boost
        if mol.lower() in bn:
          s += 2
        # include modification time as tiebreaker (seconds since epoch)
        try:
          mtime = os.path.getmtime(fp)
        except Exception:
          mtime = 0
        return (s, mtime)

      files = sorted(files, key=lambda p: score_fp(p), reverse=True)
      for fp in files:
        name_ok = mol.lower() in os.path.basename(fp).lower()
        try:
          parsed = self._parse_execution_time_from_file(fp)
        except Exception:
          parsed = None
        if name_ok and parsed and parsed > 0:
          return parsed
      return None
    except Exception:
      return None

  def _scan_and_apply_nospher(self):
    """Locate a NoSpher output, parse execution time and apply to current molecule timing."""
    try:
      # Precondition: only run NoSpher parsing if user enabled NoSpherA2 in refine settings
      try:
        nospher_enabled = OV.GetParam('snum.NoSpherA2.use_aspherical', False)
      except Exception:
        nospher_enabled = False
      if not nospher_enabled:
        return None

      parsed = self._get_nospher_refine_time_for_current()
      if parsed is None:
        return None
      mol = self.current_molecule
      if not mol or mol == 'No structure loaded':
        return None

      # Guard with file mtime so each refinement run is counted exactly once.
      # Find the file mtime of the best candidate (same lookup as parsing).
      files = self._find_nospher_files()
      current_mtime = 0.0
      if files:
        def _score(fp):
          bn = os.path.basename(fp).lower()
          s = 20 if bn.startswith(mol.lower() + '.nospher') else (10 if 'nospher' in bn else 0)
          s += 2 if mol.lower() in bn else 0
          try:
            return (s, os.path.getmtime(fp))
          except Exception:
            return (s, 0)
        best = max(files, key=_score)
        try:
          current_mtime = os.path.getmtime(best)
        except Exception:
          current_mtime = 0.0

      if mol not in self.molecule_timings:
        self.molecule_timings[mol] = {}
      last_mtime = float(self.molecule_timings[mol].get('last_nospher_mtime', 0.0))
      if current_mtime <= last_mtime:
        return None

      # New refinement result — add its duration to the running total.
      old_refine = float(self.molecule_timings[mol].get('total_refine_time', 0.0))
      self.molecule_timings[mol]['total_refine_time'] = old_refine + float(parsed)
      self.molecule_timings[mol]['last_nospher_mtime'] = current_mtime
      self.molecule_timings[mol]['last_updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
      # This refinement accumulated as idle (no mouse movement); correct it.
      self._idle_seconds = max(0.0, self._idle_seconds - parsed)
      old_stored_idle = float(self.molecule_timings[mol].get('total_idle_time', 0.0))
      self.molecule_timings[mol]['total_idle_time'] = max(0.0, old_stored_idle - parsed)
      try:
        self.save_timing_data([mol])
      except Exception as e:
        pass
      # Save the wall-clock duration separately so work deduction stays correct,
      # then zero out _session_refine_time so the display never double-counts
      # (total_refine_time from the file is already the authoritative value).
      self._nospher_wall_clock = float(self._session_refine_time)
      self._session_refine_time = 0.0
      try:
        self.update_timer_vars(push_controls=True)
        olx.html.Update()
      except Exception:
        pass
      return parsed
    except Exception as e:
      return None

  def _retry_nospher(self):
    """Called by olx.Schedule a few seconds after refine end to parse NoSpher output."""
    try:
      self._scan_and_apply_nospher()
    except Exception as e:
      pass

  def print_formula(self):
    self.check_and_switch_molecule(do_autosave=False)
    formula = {}
    for element in str(olx.xf.GetFormula('list')).split(','):
      element_type, n = element.split(':')
      print("%s: %s" %(element_type, n))
      formula.setdefault(element_type, float(n))
      
    print("Molecule: %s" % self.current_molecule)
    print("Idle time: %.1f" %(self.get_idle_time()))
    print("Model time: %.1f" %(self.get_work_time()))
    print("Work time: %.1f" %(self.get_total_work_time()))
    print("Running time: %.1f"  %(self.get_running_time()))
    try:
      olx.html.Update()
    except:
      try:
        olex.m("html.Update()")
      except:
        pass

  def get_idle_time(self):
    """Get idle time for current molecule"""
    self.check_and_switch_molecule(do_autosave=False)
    try:
      if self.current_molecule == "No structure loaded" or self.current_molecule is None:
        return 0.0
      current_idle = self._get_idle_seconds()
      total_idle = self.molecule_timings.get(self.current_molecule, {}).get('total_idle_time', 0.0)
      return round(float(total_idle + current_idle), 1)
    except Exception:
      return 0.0
  
  def get_work_time(self):
    """Get model time for current molecule, excluding idle and refinement."""
    self.check_and_switch_molecule(do_autosave=False)
    try:
      if self.current_molecule == "No structure loaded" or self.current_molecule is None:
        return 0.0
      if self.current_start_time is None:
        self.current_start_time = time.time()
        self._reset_idle_tracking(reset_gui=True)
        return 0.0
      elapsed = time.time() - self.current_start_time
      idle = self._get_idle_seconds()
      work = max(0, elapsed - idle - self._get_session_refine_wall_time())
      total_work = self.molecule_timings.get(self.current_molecule, {}).get('total_work_time', 0.0)
      result = round(float(total_work + work), 1)
      return result
    except Exception:
      return 0.0
  
  def get_total_work_time(self):
    """Get model time plus refinement time for the current molecule."""
    try:
      return round(self.get_work_time() + self.get_refine_time(), 1)
    except Exception:
      return 0.0

  def get_running_time(self):
    """Get running time for current molecule"""
    self.check_and_switch_molecule(do_autosave=False)
    try:
      if self.current_molecule == "No structure loaded" or self.current_molecule is None:
        return 0.0
      if self.current_start_time is None:
        # Timer not started yet, initialize it
        self.current_start_time = time.time()
        self._reset_idle_tracking(reset_gui=True)
        return 0.0
      elapsed = time.time() - self.current_start_time
      total_run = self.molecule_timings.get(self.current_molecule, {}).get('total_run_time', 0.0)
      return round(float(total_run + elapsed), 1)
    except Exception:
      return 0.0
  
  def get_molecule_name(self):
    """Get the current structure/molecule name"""
    self.check_and_switch_molecule(do_autosave=False)
    return self.current_molecule if self.current_molecule else "No structure loaded"
  
  def update_timing(self):
    """Force update and save current molecule timing"""
    self.check_and_switch_molecule()
    self.save_current_molecule_timing()
    return "Timing saved and updated"
  
  def update_timer_vars(self, push_controls=True):
    self.check_and_switch_molecule(do_autosave=False)
    mol = self.current_molecule
    if not mol or mol == "No structure loaded":
      return
    OV.SetVar('TIMER_MOL', mol)
    if push_controls:
      try:
        OV.SetControlValue('TIMER_MOL', mol)
      except Exception:
        pass
    # Provide current user displayname for the UI
    try:
      user_display = ''
      try:
        user_display = self._get_user_info().get('displayname') or ''
      except Exception:
        user_display = ''
      if not user_display:
        stored = self.molecule_timings.get(mol, {}).get('user', {})
        user_display = (stored or {}).get('displayname') or ''
      OV.SetVar('TIMER_USER', user_display)
      if push_controls:
        try:
          OV.SetControlValue('TIMER_USER', user_display)
        except Exception:
          pass
    except Exception:
      pass
    elapsed = 0.0
    if self.current_start_time is not None:
      elapsed = max(0.0, time.time() - self.current_start_time)
    current_idle = self._get_idle_seconds()

    try:
      nospher_enabled = bool(OV.GetParam('snum.NoSpherA2.use_aspherical', False))
    except Exception:
      nospher_enabled = False
    # When NoSpher is enabled, total_refine_time is authoritative (set from the file)
    # and _session_refine_time has been zeroed out in _scan_and_apply_nospher.
    # For work, deduct both session refine and any NoSpher wall-clock.
    wall_refine = self._get_session_refine_wall_time()
    model_time = (
      self.molecule_timings[mol].get('total_work_time', 0.0) +
      max(0.0, elapsed - current_idle - wall_refine)
    )
    refine_time = self.molecule_timings[mol].get('total_refine_time', 0.0) + self._session_refine_time
    totals = {
      'WORK': model_time,
      'TOTAL_WORK': model_time + refine_time,
      'REFINE': refine_time,
      'IDLE': self.molecule_timings[mol].get('total_idle_time', 0.0) + current_idle,
      'RUN': self.molecule_timings[mol].get('total_run_time', 0.0) + elapsed,
    }

    for item, seconds in totals.items():
      t = self._format_time(seconds)
      ctrl = f'TIMER_{item}'
      OV.SetVar(ctrl, t)
      if push_controls:
        try:
          OV.SetControlValue(ctrl, t)
        except Exception:
          pass

    try:
      wfn_t = self._get_wavefunction_time_str(mol, self.molecule_timings.get(mol, {}))
    except Exception:
      wfn_t = 'N/A'
    OV.SetVar('TIMER_WFN', wfn_t)
    if push_controls:
      try:
        OV.SetControlValue('TIMER_WFN', wfn_t)
      except Exception:
        pass
    total_wfn_t = self._get_total_wavefunction_time_str(mol, self.molecule_timings.get(mol, {}))
    OV.SetVar('TIMER_TOTAL_WFN', total_wfn_t)
    if push_controls:
      try:
        OV.SetControlValue('TIMER_TOTAL_WFN', total_wfn_t)
      except Exception:
        pass

  def refresh_display(self):
    """Refresh the display to show current timing"""
    self.check_and_switch_molecule(do_autosave=False)
    self.update_timer_vars(push_controls=True)
    self._post_work_time_notification()
    olx.html.Update()
    return "Display refreshed"
  
  def reset_current_timing(self):
    """Reset timing for current molecule"""
    # Ensure we use the same molecule key format as stored in `molecule_timings`
    self.check_and_switch_molecule(do_autosave=False)
    mol_name = self.current_molecule
    if mol_name and mol_name != "No structure loaded":
      confirmed = OV.Alert(
        'Warning',
        "Do you confirm resetting the recorded timing of '%s'?\nAll its work, refine and idle time will be permanently deleted." % mol_name,
        'YN'
      )
      if not confirmed or 'Y' not in str(confirmed).upper():
        return "Reset cancelled"
      if mol_name in self.molecule_timings:
        del self.molecule_timings[mol_name]
        self.save_timing_data()
      self.current_start_time = time.time()
      self.current_idle_start = 0
      self._reset_idle_tracking(reset_gui=True)
      try:
        olx.html.Update()
      except:
        pass
      return "Timing reset for %s" % mol_name
    return "No structure loaded"
  
  def get_timing_history(self):
    """Get formatted HTML table of timing history for all molecules"""
    self.check_and_switch_molecule(do_autosave=False)
    
    # Get current session times
    current_work = 0.0
    current_idle = 0.0
    current_total = 0.0
    
    if self.current_molecule and self.current_molecule != "No structure loaded" and self.current_start_time is not None:
      elapsed = time.time() - self.current_start_time
      idle = self._get_idle_seconds()
      current_work = max(0, elapsed - idle - self._get_session_refine_wall_time())
      current_idle = idle
      current_total = elapsed
    
    # Collect all molecules to display (including current even if not in history)
    molecules_to_show = {}
    
    # Add all saved molecules (skip empty or placeholder keys)
    for mol_name, data in self.molecule_timings.items():
      try:
        if not mol_name or str(mol_name).strip() == '' or mol_name == "No structure loaded":
          continue
      except Exception:
        continue
      updated = data.get('last_updated', 'Unknown')
      try:
        s = str(updated).strip()
        if s and s not in ('Unknown', 'Active Now'):
          dt = None
          try:
            dt = datetime.fromisoformat(s)
          except Exception:
            for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S'):
              try:
                dt = datetime.strptime(s, fmt)
                break
              except Exception:
                pass
          if dt is not None:
            updated = dt.strftime('%Y-%m-%d %H:%M:%S')
      except Exception:
        pass
      molecules_to_show[mol_name] = {
        'work': data.get('total_work_time', 0.0),
        'refine': data.get('total_refine_time', 0.0),
        'idle': data.get('total_idle_time', 0.0),
        'total': data.get('total_run_time', 0.0),
        'manually_edited_times': data.get('manually_edited_times', False),
        'updated': updated,
        'is_current': False
      }
    
    # Current session refine for display
    current_session_refine = self._session_refine_time

    # Add or update current molecule
    if self.current_molecule and self.current_molecule != "No structure loaded":
      if self.current_molecule in molecules_to_show:
        molecules_to_show[self.current_molecule]['work'] += current_work
        molecules_to_show[self.current_molecule]['refine'] += current_session_refine
        molecules_to_show[self.current_molecule]['idle'] += current_idle
        molecules_to_show[self.current_molecule]['total'] += current_total
        molecules_to_show[self.current_molecule]['updated'] = "Active Now"
        molecules_to_show[self.current_molecule]['is_current'] = True
      else:
        # Current molecule not in history yet, show it anyway
        molecules_to_show[self.current_molecule] = {
          'work': current_work,
          'refine': current_session_refine,
          'idle': current_idle,
          'total': current_total,
          'manually_edited_times': False,
          'updated': "Active Now",
          'is_current': True
        }
    
    if not molecules_to_show:
      return "<tr><td colspan='6' style='text-align:center;'>No timing data available.<br/>Load a structure to start tracking.</td></tr>"
    
    html_rows = []
    # Sort by current first, then by last updated
    sorted_molecules = sorted(
      molecules_to_show.items(),
      key=lambda x: (not x[1]['is_current'], x[1]['updated'] if x[1]['updated'] != "Active Now" else "9999"),
      reverse=True
    )
    
    # Limit to 5 latest structures
    sorted_molecules = sorted_molecules[:5]
    
    for mol_name, data in sorted_molecules:
      total_work_str = self._format_time(data['work'] + data['refine'])
      refine_str = self._format_time(data['refine'])
      wfn_str = self._get_wavefunction_time_str(mol_name, data)
      total_wfn_str = self._get_total_wavefunction_time_str(mol_name, data)
      
      # Highlight current molecule
      manually_edited = data.get('manually_edited_times', False)
      bg_color = self._row_bg_colour(manually_edited, data['is_current'])
      row_class = " class='timerplus-manually-edited'" if manually_edited else ""

      name_link = self._molecule_name_link(mol_name)
      html_rows.append(
        "<tr%s style='background-color: %s;'>" % (row_class, bg_color) +
        "<td width='25%%' style='padding:6px;'>%s</td>" % name_link +
        "<td width='12%%' style='padding:6px; text-align:center;'>%s</td>" % total_work_str +
        "<td width='12%%' style='padding:6px; text-align:center;'>%s</td>" % refine_str +
        "<td width='12%%' style='padding:6px; text-align:center;'>%s</td>" % wfn_str +
        "<td width='12%%' style='padding:6px; text-align:center;'>%s</td>" % total_wfn_str +
        "<td width='27%%' style='padding:6px; text-align:center;'>%s</td>" % self._short_date(data['updated']) +
        "</tr>"
      )
    
    return "\n".join(html_rows)

  def _short_name(self, name, max_len=30):
    """Shorten a long molecule name to 'head...tail', cutting at underscores
    where possible: 'm_C1-9exp_exp_3639_exp_3644_exp_3642_more' becomes
    'm_C1-9exp..._more'."""
    name = str(name)
    if len(name) <= max_len:
      return name
    budget = max_len - 3
    parts = name.split('_')
    if len(parts) > 2:
      # tail: last part(s), at least a few characters
      i = len(parts) - 1
      tail = '_' + parts[i]
      while i > 2 and len(tail) < 5 and len(tail) + 1 + len(parts[i - 1]) <= budget // 2:
        i -= 1
        tail = '_' + parts[i] + tail
      # head: leading parts, as many as fit
      head = parts[0]
      for p in parts[1:i]:
        if len(head) + 1 + len(p) + len(tail) > budget:
          break
        head += '_' + p
      if len(head) >= budget // 3 and len(head) + len(tail) <= budget:
        return head + '...' + tail
    n_tail = max_len // 3
    return name[:max_len - n_tail - 3] + '...' + name[-n_tail:]

  def _molecule_name_link(self, mol_name, close_history=False, close_search=False):
    """Render a molecule name link, optionally closing its history popup."""
    safe_name = str(mol_name).replace("\\", "\\\\").replace("'", "\\'")
    safe_name = safe_name.replace("\r", "\\r").replace("\n", "\\n")
    if close_search:
      opener = 'open_molecule_from_search_results'
    elif close_history:
      opener = 'open_molecule_from_history'
    else:
      opener = 'open_molecule'
    command = html_lib.escape(
      "spy.TimerPlus.%s('%s')" % (opener, safe_name), quote=True)
    display_name = html_lib.escape(self._short_name(mol_name))
    return "<a href=\"%s\" target=\"Click to open molecule\"><b>%s</b></a>" % (command, display_name)

  def _edit_history_link(self, mol_name):
    """Render an edit link that opens the selected molecule's history editor."""
    safe_name = str(mol_name).replace("\\", "\\\\").replace("'", "\\'")
    safe_name = safe_name.replace("\r", "\\r").replace("\n", "\\n")
    command = html_lib.escape(
      "spy.TimerPlus.edit_history_for('%s')" % safe_name, quote=True)
    return "<a href=\"%s\" target=\"Click to add a comment or edit timing\">Edit</a>" % command

  def _theme_colour(self, param, fallback):
    """Return a skin colour as '#rrggbb', falling back if the param is unset."""
    try:
      c = OV.GetParam(param)
      if c is None:
        return fallback
      return c.hexadecimal if hasattr(c, 'hexadecimal') else str(c)
    except Exception:
      return fallback

  def _is_dark_theme(self):
    c = self._theme_colour('gui.html.table_bg_colour', '#ffffff').lstrip('#')
    try:
      r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    except Exception:
      return False
    return (0.299 * r + 0.587 * g + 0.114 * b) < 128

  def muted_colour(self):
    """Secondary/hint text colour from the skin."""
    return self._theme_colour('gui.grey', '#666666')

  def error_colour(self):
    """Error text colour from the skin."""
    return self._theme_colour('gui.red', '#c0392b')

  def warning_colour(self):
    """Warning text colour readable on the active skin's background."""
    return "#f0a050" if self._is_dark_theme() else "#a04000"

  def _row_bg_colour(self, manually_edited, is_current):
    """Row background that follows the active skin (light or dark)."""
    dark = self._is_dark_theme()
    if manually_edited:
      return "#4a4220" if dark else "#fff2a8"
    if is_current:
      return self._theme_colour('gui.html.table_group_header_colour', "#30363f" if dark else "#e8f4f8")
    return self._theme_colour('gui.html.table_bg_colour', "#20242b" if dark else "#ffffff")

  def _short_date(self, updated):
    """'2026-10-05 16:11:17' -> 'Mon 5th Oct, 16:11'; the year is added
    when it is not the current one. Other strings (e.g. 'Active Now') are
    returned unchanged."""
    try:
      dt = datetime.strptime(str(updated), '%Y-%m-%d %H:%M:%S')
    except ValueError:
      return updated
    day = dt.day
    if 10 <= day % 100 <= 20:
      suffix = 'th'
    else:
      suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(day % 10, 'th')
    s = '%s %d%s %s' % (dt.strftime('%a'), day, suffix, dt.strftime('%b'))
    if dt.year != datetime.now().year:
      s += ' %d' % dt.year
    return s + dt.strftime(', %H:%M')

  def open_molecule(self, mol_name):
    """Open a molecule from the history: the file (and CIF data block) it
    was opened from; for entries recorded before that was stored, its
    <sNum>.res/.ins/.cif in its folder or in a sibling folder named <sNum>
    (older entries may carry the folder of the structure opened next);
    failing all that, the folder itself."""
    data = self.molecule_timings.get(mol_name) or {}
    fn = data.get('filepath') or ''
    if fn and os.path.isfile(fn):
      if data.get('data_block') is not None:
        olex.m('reap "%s#%s"' % (fn, data['data_block']))
      else:
        olex.m('reap "%s"' % fn)
      return
    folder = data.get('sNumPath') or ''
    sNum = data.get('sNum') or data.get('base_sNum') or mol_name
    if not folder or not os.path.isdir(folder):
      print("TimerPlus: no folder known for '%s'" % mol_name)
      return
    for d in (folder, os.path.join(os.path.dirname(folder), sNum)):
      for ext in ('res', 'ins', 'cif'):
        fn = os.path.join(d, '%s.%s' % (sNum, ext))
        if os.path.exists(fn):
          olex.m('reap "%s"' % fn)
          return
    print("TimerPlus: no %s.res/.ins/.cif in %s -- opening the folder" % (sNum, folder))
    olex.m('shell "%s"' % folder)

  def open_molecule_from_history(self, mol_name):
    """Close the History popup before opening the selected molecule."""
    if OV.IsPopup('TimerPlus_history'):
      OV.EndModal('TimerPlus_history', 0)
    self.open_molecule(mol_name)

  def open_molecule_from_search_results(self, mol_name):
    """Close search results, then defer closing History and opening the molecule."""
    if OV.IsPopup('TimerPlus_search_results'):
      OV.EndModal('TimerPlus_search_results', 0)
    safe_name = str(mol_name).replace("\\", "\\\\").replace("'", "\\'")
    safe_name = safe_name.replace("\r", "\\r").replace("\n", "\\n")
    olx.Schedule(1, "spy.TimerPlus._open_molecule_after_search_results('%s')" % safe_name)

  def _open_molecule_after_search_results(self, mol_name):
    """Close History and open the selected molecule after the search modal exits."""
    if OV.IsPopup('TimerPlus_history'):
      OV.EndModal('TimerPlus_history', 0)
    self.open_molecule(mol_name)

  def get_timing_history_popup(self):
    """Get formatted HTML table of ALL timing history for popup (no 5-item limit)"""
    self.check_and_switch_molecule(do_autosave=False)
    
    # Get current session times
    current_work = 0.0
    current_idle = 0.0
    current_total = 0.0
    
    if self.current_molecule and self.current_molecule != "No structure loaded" and self.current_start_time is not None:
      elapsed = time.time() - self.current_start_time
      idle = self._get_idle_seconds()
      current_work = max(0, elapsed - idle - self._get_session_refine_wall_time())
      current_idle = idle
      current_total = elapsed
    
    # Collect all molecules to display (including current even if not in history)
    molecules_to_show = {}
    
    # Add all saved molecules (skip empty or placeholder keys)
    for mol_name, data in self.molecule_timings.items():
      try:
        if not mol_name or str(mol_name).strip() == '' or mol_name == "No structure loaded":
          continue
      except Exception:
        continue
      updated = data.get('last_updated', 'Unknown')
      try:
        s = str(updated).strip()
        if s and s not in ('Unknown', 'Active Now'):
          dt = None
          try:
            dt = datetime.fromisoformat(s)
          except Exception:
            for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S'):
              try:
                dt = datetime.strptime(s, fmt)
                break
              except Exception:
                pass
          if dt is not None:
            updated = dt.strftime('%Y-%m-%d %H:%M:%S')
      except Exception:
        pass
      molecules_to_show[mol_name] = {
        'work': data.get('total_work_time', 0.0),
        'refine': data.get('total_refine_time', 0.0),
        'idle': data.get('total_idle_time', 0.0),
        'total': data.get('total_run_time', 0.0),
        'comment': data.get('comment', ''),
        'manually_edited_times': data.get('manually_edited_times', False),
        'updated': updated,
        'is_current': False
      }
    
    # Current session refine for display
    current_session_refine = self._session_refine_time

    # Add or update current molecule
    if self.current_molecule and self.current_molecule != "No structure loaded":
      if self.current_molecule in molecules_to_show:
        molecules_to_show[self.current_molecule]['work'] += current_work
        molecules_to_show[self.current_molecule]['refine'] += current_session_refine
        molecules_to_show[self.current_molecule]['idle'] += current_idle
        molecules_to_show[self.current_molecule]['total'] += current_total
        molecules_to_show[self.current_molecule]['updated'] = "Active Now"
        molecules_to_show[self.current_molecule]['is_current'] = True
      else:
        # Current molecule not in history yet, show it anyway
        molecules_to_show[self.current_molecule] = {
          'work': current_work,
          'refine': current_session_refine,
          'idle': current_idle,
          'total': current_total,
          'comment': '',
          'manually_edited_times': False,
          'updated': "Active Now",
          'is_current': True
        }
    
    flt = getattr(self, '_person_filter', '')
    if flt:
      try:
        self.save_current_molecule_timing(reset_idle=False)
        sql = "SELECT name, work, refine, idle, last_updated, displayname FROM timerplus_person"
        if flt == 'Unknown':
          rows = self._db().execute(sql).fetchall()
        else:
          rows = self._db().execute(sql + " WHERE person_key = ?", (flt,)).fetchall()
      except Exception as e:
        return "<tr><td colspan='10'>Could not read persons: %s</td></tr>" % html_lib.escape(str(e))

      # Structures are named "<name> [<person>]"; a name without a tag has no person, whoever was recorded
      per = {}
      for n, w, rf, i, upd, dn in rows:
        tagged = n.endswith(']')
        if flt == 'Unknown':
          if tagged:
            continue
        elif not (dn and n.endswith('[%s]' % dn)):
          continue
        p = per.setdefault(n, [n, 0.0, 0.0, 0.0, upd])
        p[1] += w or 0.0
        p[2] += rf or 0.0
        p[3] += i or 0.0
        p[4] = max(p[4] or '', upd or '')
      molecules_to_show = {n: d for n, d in molecules_to_show.items() if n in per}
      for n, d in molecules_to_show.items():
        d['work'], d['refine'], d['idle'] = per[n][1] or 0.0, per[n][2] or 0.0, per[n][3] or 0.0
        if not d['is_current']:
          d['updated'] = per[n][4] or d['updated']
      if not molecules_to_show:
        return "<tr><td colspan='10' style='text-align:center;'>No structures recorded for this person.</td></tr>"

    if not molecules_to_show:
      return "<tr><td colspan='10' style='text-align:center;'>No timing data available.<br/>Load a structure to start tracking.</td></tr>"
    
    html_rows = []
    # Sort by current first, then by last updated
    sorted_molecules = sorted(
      molecules_to_show.items(),
      key=lambda x: (not x[1]['is_current'], x[1]['updated'] if x[1]['updated'] != "Active Now" else "9999"),
      reverse=True
    )
    
    # NO 5-item limit for popup - show all
    
    for mol_name, data in sorted_molecules:
      work_str = self._format_time(data['work'])
      total_work_str = self._format_time(data['work'] + data['refine'])
      refine_str = self._format_time(data['refine'])
      idle_str = self._format_time(data['idle'])
      wfn_str = self._get_wavefunction_time_str(mol_name, data)
      total_wfn_str = self._get_total_wavefunction_time_str(mol_name, data)
      
      # Highlight current molecule
      manually_edited = data.get('manually_edited_times', False)
      bg_color = self._row_bg_colour(manually_edited, data['is_current'])
      row_class = " class='timerplus-manually-edited'" if manually_edited else ""
      
      name_link = self._molecule_name_link(mol_name, close_history=True)
      edit_link = self._edit_history_link(mol_name)
      comment = html_lib.escape(str(data.get('comment') or ''))
      html_rows.append(
        "<tr%s style='background-color: %s;'>" % (row_class, bg_color) +
        "<td width='14%%' style='padding:6px;'>%s</td>" % name_link +
        "<td width='7%%' style='padding:6px; text-align:center;'>%s</td>" % total_work_str +
        "<td width='7%%' style='padding:6px; text-align:center;'>%s</td>" % work_str +
        "<td width='7%%' style='padding:6px; text-align:center;'>%s</td>" % refine_str +
        "<td width='7%%' style='padding:6px; text-align:center;'>%s</td>" % idle_str +
        "<td width='7%%' style='padding:6px; text-align:center;'>%s</td>" % wfn_str +
        "<td width='7%%' style='padding:6px; text-align:center;'>%s</td>" % total_wfn_str +
        "<td width='9%%' style='padding:6px; text-align:center;'>%s</td>" % data['updated'] +
        "<td width='24%%' style='padding:6px;'>%s</td>" % comment +
        "<td width='11%%' style='padding:6px; text-align:center;'>%s</td>" % edit_link +
        "</tr>"
      )
    
    return "\n".join(html_rows)
  
  def _get_history_popup_layout(self):
    """Return popup dimensions and left/right positions within the Olex2 window."""
    try:
      window = [int(value) for value in olx.GetWindowSize().split(',')]
      origin_x, origin_y, area_width, area_height = window[:4]
      popup_width = max(1, min(800, (area_width - 36) // 2))
      popup_height = max(1, min(500, area_height - 80))
      top = origin_y + 40
      left = origin_x + 12
      right = left + popup_width + 12
      return popup_width, popup_height, left, right, top
    except Exception:
      return 800, 500, None, None, None

  def _get_edit_popup_layout(self):
    """Return an edit popup layout centered within the Olex2 window."""
    try:
      origin_x, origin_y, area_width, area_height = [
        int(value) for value in olx.GetWindowSize().split(',')
      ][:4]
      width = min(600, max(1, area_width - 24))
      height = min(400, max(1, area_height - 48))
      left = origin_x + (area_width - width) // 2
      top = origin_y + (area_height - height) // 2
      return width, height, left, top
    except Exception:
      return 600, 400, None, None

  def show_history(self):
    """Open a popup window showing the full timing history."""
    try:
      # Popup a simple HTML page bundled with the plugin that displays the history
      wFilePath = os.path.join(self.p_path, 'timerplus_history.htm')
      width, height, left, right, top = self._get_history_popup_layout()
      # Use a named popup so multiple calls reuse the same window
      try:
        olx.Popup('TimerPlus_history', wFilePath, b="tcr", t="TimerPlus History", w=width, h=height, x=left, y=top)
      except Exception:
        if left is not None and top is not None:
          olx.Popup('TimerPlus_history', wFilePath, x=left, y=top)
        else:
          olx.Popup('TimerPlus_history', wFilePath)
      if not self._history_modal_open:
        self._history_modal_open = True
        try:
          OV.ShowModal('TimerPlus_history')
        finally:
          self._history_modal_open = False
    except Exception as e:
      print("TimerPlus: could not open history popup: %s" % str(e))

  def show_search_results(self, restore_history=False):
    """Open or refresh the separate search-results popup."""
    if self._history_modal_open and not restore_history:
      if OV.IsPopup('TimerPlus_history'):
        OV.EndModal('TimerPlus_history', 0)
      olx.Schedule(1, "spy.TimerPlus._show_search_results_after_history()")
      return

    wFilePath = os.path.join(self.p_path, 'timerplus_search_results.htm')
    width, height, left, right, top = self._get_history_popup_layout()
    try:
      olx.Popup('TimerPlus_search_results', wFilePath, b="tcr", t="TimerPlus Search Results", w=width, h=height, x=right, y=top)
    except Exception:
      if right is not None and top is not None:
        olx.Popup('TimerPlus_search_results', wFilePath, x=right, y=top)
      else:
        olx.Popup('TimerPlus_search_results', wFilePath)
    try:
      OV.ShowModal('TimerPlus_search_results')
    finally:
      if restore_history:
        self.show_history()

  def _show_search_results_after_history(self):
    if self._history_modal_open:
      olx.Schedule(1, "spy.TimerPlus._show_search_results_after_history()")
      return
    self.show_search_results(restore_history=True)

  _TIMING_EDIT_FIELDS = ('EDIT_MOL', 'EDIT_WORK', 'EDIT_REFINE', 'EDIT_IDLE', 'EDIT_RUN')

  def _set_timing_fields_locked(self, locked):
    """Show the edit popup's name/time fields as locked or editable.

    The fields stay enabled: Windows draws disabled text boxes in its own
    light grey, ignoring the skin. Locked fields get the skin's muted text
    colour instead, and update_history_from_popup ignores their values."""
    colour = self.muted_colour() if locked else self._theme_colour('gui.html.font_colour', '#000000')
    for name in self._TIMING_EDIT_FIELDS:
      try:
        OV.SetControlFG('TimerPlus_history_edit.' + name, colour, check=False)
      except Exception:
        pass

  def set_timing_edit_enabled(self, state):
    """Require confirmation before enabling edits to timing data or molecule name."""
    enabled = str(state).strip().lower() in ('true', '1', 'yes', 'y')
    if enabled:
      confirmed = OV.Alert(
        'Edit Timing History',
        'Changing the molecule timing values will overwrite the recorded history. Changing the molecule name will create a snapshot of the current state with the selected name. Continue?',
        'YN'
      )
      if not confirmed or 'Y' not in str(confirmed).upper():
        enabled = False
        OV.SetControlState('TimerPlus_history_edit.EDIT_TIMING_EDIT', 'false', check=False)

    if not enabled:
      # Put back the stored values in case something was typed while locked
      try:
        mol = OV.GetVar('TIMER_ORIG_MOL') or OV.GetVar('TIMER_MOL')
        comment = olx.html.GetValue('TimerPlus_history_edit.EDIT_COMMENT')
        self.set_edit_work(mol)  # also resets the comment, so keep the typed one
        olx.html.SetValue('TimerPlus_history_edit.EDIT_COMMENT', comment)
        olx.html.SetValue('TimerPlus_history_edit.EDIT_MOL', mol)
      except Exception:
        pass
    self._set_timing_fields_locked(not enabled)

  def _initialize_timing_edit_controls(self, mol_name):
    """Restore the timing-edit checkbox state for a previously edited molecule."""
    rec = self.molecule_timings.get(str(mol_name), {})
    enabled = bool(rec.get('manually_edited_times', False))
    value = 'true' if enabled else 'false'
    OV.SetControlState('TimerPlus_history_edit.EDIT_TIMING_EDIT', value, check=False)
    self._set_timing_fields_locked(not enabled)

  def edit_history(self, restore_history=False):
    """Open the edit form popup for timing history."""
    if self._history_modal_open and not restore_history:
      if OV.IsPopup('TimerPlus_history'):
        OV.EndModal('TimerPlus_history', 0)
      olx.Schedule(1, "spy.TimerPlus._show_edit_after_history()")
      return
    try:
      wFilePath = os.path.join(self.p_path, 'timerplus_history_edit.htm')
      width, height, left, top = self._get_edit_popup_layout()
      try:
        olx.Popup('TimerPlus_history_edit', wFilePath, b="tcr", t="Edit Timing History", w=width, h=height, x=left, y=top)
      except Exception:
        if left is not None and top is not None:
          olx.Popup('TimerPlus_history_edit', wFilePath, x=left, y=top)
        else:
          olx.Popup('TimerPlus_history_edit', wFilePath)
      OV.ShowModal('TimerPlus_history_edit')
    except Exception as e:
      print("TimerPlus: could not open edit history popup: %s" % str(e))

  def edit_history_for(self, mol_name, restore_history=False):
    """Open the edit popup prefilled for a specific molecule name."""
    if self._history_modal_open and not restore_history:
      if OV.IsPopup('TimerPlus_history'):
        OV.EndModal('TimerPlus_history', 0)
      safe_name = str(mol_name).replace("\\", "\\\\").replace("'", "\\'")
      safe_name = safe_name.replace("\r", "\\r").replace("\n", "\\n")
      olx.Schedule(1, "spy.TimerPlus._show_edit_after_history('%s')" % safe_name)
      return
    try:
      name = str(mol_name)
      # Set TIMER_MOL so the popup template can read it immediately via GetVar
      try:
        OV.SetVar('TIMER_MOL', name)
      except Exception:
        pass
      try:
        OV.SetVar('TIMER_ORIG_MOL', name)
      except Exception:
        pass
      # Also set time vars so inputs can be prefilled from template
      try:
        rec = self.molecule_timings.get(name, {})
        work_val = self._format_time(float(rec.get('total_work_time', 0.0) or 0.0))
        refine_val = self._format_time(float(rec.get('total_refine_time', 0.0) or 0.0))
        idle_val = self._format_time(float(rec.get('total_idle_time', 0.0) or 0.0))
        run_val = self._format_time(float(rec.get('total_run_time', 0.0) or 0.0))
        comment_val = str(rec.get('comment', '') or '')
        try:
          OV.SetVar('TIMER_WORK', work_val)
        except Exception:
          pass
        try:
          OV.SetVar('TIMER_REFINE', refine_val)
        except Exception:
          pass
        try:
          OV.SetVar('TIMER_IDLE', idle_val)
        except Exception:
          pass
        try:
          OV.SetVar('TIMER_RUN', run_val)
        except Exception:
          pass
        try:
          OV.SetVar('TIMER_COMMENT', comment_val)
        except Exception:
          pass
      except Exception:
        pass
      width, height, left, top = self._get_edit_popup_layout()
      wFilePath = os.path.join(self.p_path, 'timerplus_history_edit.htm')
      try:
        olx.Popup('TimerPlus_history_edit', wFilePath, b="tcr", t="Edit Timing History", w=width, h=height, x=left, y=top)
      except Exception:
        if left is not None and top is not None:
          olx.Popup('TimerPlus_history_edit', wFilePath, x=left, y=top)
        else:
          olx.Popup('TimerPlus_history_edit', wFilePath)
      try:
        self._initialize_timing_edit_controls(name)
      except Exception as e:
        print("TimerPlus: could not restore timing edit controls: %s" % e)
      # Ensure the fields are set after popup is created
      try:
        # Set the molecule display and the work time (try both qualified and bare names)
        try:
          olx.html.SetValue('TimerPlus_history_edit.EDIT_MOL', name)
        except Exception:
          pass
        try:
          olx.html.SetValue('EDIT_MOL', name)
        except Exception:
          pass
        try:
          self.set_edit_work(name)
        except Exception:
          pass
        # Also schedule a delayed prefill in case the popup wasn't ready yet
        try:
          safe = name.replace("\\", "\\\\").replace("'", "\\'")
          olx.Schedule(1, "spy.TimerPlus.set_edit_work('%s')" % safe)
        except Exception:
          pass
      except Exception:
        pass
      OV.ShowModal('TimerPlus_history_edit')
    except Exception as e:
      print("TimerPlus: could not open edit history popup: %s" % str(e))

  def _show_edit_after_history(self, mol_name=""):
    if self._history_modal_open:
      safe_name = str(mol_name).replace("\\", "\\\\").replace("'", "\\'")
      safe_name = safe_name.replace("\r", "\\r").replace("\n", "\\n")
      command = "spy.TimerPlus._show_edit_after_history('%s')" % safe_name
      olx.Schedule(1, command)
      return

    if mol_name:
      self.edit_history_for(mol_name, restore_history=True)
    else:
      self.edit_history(restore_history=True)
    self.show_history()

  def _prefill_edit_popup(self, mol_name):
    """Helper scheduled to prefill popup controls if immediate SetValue failed."""
    try:
      name = str(mol_name)
      try:
        olx.html.SetValue('TimerPlus_history_edit.EDIT_MOL', name)
      except Exception:
        pass
      try:
        olx.html.SetValue('EDIT_MOL', name)
      except Exception:
        pass
      try:
        self.set_edit_work(name)
      except Exception:
        pass
      try:
        olx.html.Update()
      except Exception:
        pass
    except Exception:
      pass
  
  def _format_time(self, seconds):
    """Format seconds using the configured display resolution."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    try:
      resolution = str(OV.GetParam('TimerPlus.time_resolution', 'minute')).lower()
    except Exception:
      resolution = 'minute'
    if resolution == 'minute':
      if seconds%60 >= 30:
            minutes += 1
            if minutes >= 60:
              hours += 1
              minutes = 0
      return "%02d:%02d" % (hours, minutes)
    secs = int(seconds % 60)
    return "%02d:%02d:%02d" % (hours, minutes, secs)

  def _parse_orca_total_runtime_seconds(self, log_path):
    """Extract TOTAL RUN TIME from an ORCA log file and return seconds."""
    try:
      if not log_path or not os.path.exists(log_path):
        return None
      runtime_line = None
      with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
          if 'TOTAL RUN TIME:' in line:
            runtime_line = line.strip()
      if not runtime_line:
        return None

      m = re.search(
        r'TOTAL RUN TIME:\s*(\d+)\s+days\s+(\d+)\s+hours\s+(\d+)\s+minutes\s+(\d+)\s+seconds(?:\s+(\d+)\s+msec)?',
        runtime_line,
        re.IGNORECASE
      )
      if not m:
        return None

      days = int(m.group(1))
      hours = int(m.group(2))
      minutes = int(m.group(3))
      seconds = int(m.group(4))
      msec = int(m.group(5) or 0)
      return float(days * 86400 + hours * 3600 + minutes * 60 + seconds) + (float(msec) / 1000.0)
    except Exception:
      return None

  def _find_orca_log_for_molecule(self, mol_name, data=None):
    """Resolve best _orca.log path for a molecule entry."""
    try:
      rec = dict(self.molecule_timings.get(mol_name, {}) or {})
      if data:
        rec.update(data)
      base_name = str(rec.get('base_sNum') or mol_name or '').strip()
      # Remove optional user suffix: "name [User]" -> "name"
      if base_name.endswith(']') and ' [' in base_name:
        base_name = base_name.rsplit(' [', 1)[0].strip()

      candidate_dirs = []
      sdir = rec.get('sNumPath') or rec.get('filepath')
      if sdir and os.path.exists(sdir):
        candidate_dirs.append(sdir)
        candidate_dirs.append(os.path.join(sdir, 'olex2', 'Wfn_job'))
        candidate_dirs.append(os.path.join(sdir, 'Wfn_job'))

      # Fallback to Olex2 data samples area
      if base_name:
        candidate_dirs.append(os.path.join(instance_path, 'samples', base_name))
        candidate_dirs.append(os.path.join(instance_path, 'samples', base_name, 'olex2', 'Wfn_job'))

      checked = []
      for dpath in candidate_dirs:
        try:
          if not dpath or not os.path.exists(dpath):
            continue
          for stem in (base_name, mol_name):
            if not stem:
              continue
            p = os.path.join(dpath, '%s_orca.log' % stem)
            checked.append(p)
            if os.path.exists(p):
              return p
        except Exception:
          continue

      # Last fallback: pick newest _orca.log in candidate dirs
      newest = None
      newest_mtime = -1.0
      for dpath in candidate_dirs:
        try:
          if not dpath or not os.path.exists(dpath):
            continue
          for fn in os.listdir(dpath):
            if not fn.lower().endswith('_orca.log'):
              continue
            p = os.path.join(dpath, fn)
            mt = os.path.getmtime(p)
            if mt > newest_mtime:
              newest_mtime = mt
              newest = p
        except Exception:
          continue
      return newest
    except Exception:
      return None

  def _get_wfn_job_dirs(self, mol_name, data=None):
    """Return existing Wfn_job directories for the molecule."""
    try:
      rec = dict(self.molecule_timings.get(mol_name, {}) or {})
      if data:
        rec.update(data)
      base_name = str(rec.get('base_sNum') or mol_name or '').strip()
      if base_name.endswith(']') and ' [' in base_name:
        base_name = base_name.rsplit(' [', 1)[0].strip()

      candidates = []
      sdir = rec.get('sNumPath') or rec.get('filepath')
      if sdir:
        if os.path.basename(os.path.normpath(sdir)).lower() == 'wfn_job':
          candidates.append(sdir)
        candidates.extend((
          os.path.join(sdir, 'olex2', 'Wfn_job'),
          os.path.join(sdir, 'Wfn_job')
        ))
      if base_name:
        candidates.extend((
          os.path.join(instance_path, 'samples', base_name, 'olex2', 'Wfn_job'),
          os.path.join(instance_path, 'samples', base_name, 'Wfn_job')
        ))

      for candidate in candidates:
        if os.path.isdir(candidate):
          return [candidate]
      return []
    except Exception:
      return []

  def _get_wavefunction_time_str(self, mol_name, data=None):
    """Return formatted wave-function runtime for molecule from its own _orca.log or N/A."""
    try:
      p = self._find_orca_log_for_molecule(mol_name, data)
      sec = self._parse_orca_total_runtime_seconds(p)
      if sec is None:
        return 'N/A'
      return self._format_time(sec)
    except Exception:
      return 'N/A'

  def _get_total_wavefunction_time_str(self, mol_name, data=None):
    """Sum WFN runtimes from all current and backup jobs in Wfn_job."""
    try:
      logs = []
      seen = set()
      for directory in self._get_wfn_job_dirs(mol_name, data):
        for root, dirs, files in os.walk(directory):
          for filename in files:
            if not filename.lower().endswith('_orca.log'):
              continue
            path = os.path.join(root, filename)
            normalized = os.path.normcase(os.path.abspath(path))
            if normalized not in seen:
              seen.add(normalized)
              logs.append(path)

      runtimes = [
        seconds for seconds in (
          self._parse_orca_total_runtime_seconds(path) for path in logs
        ) if seconds is not None
      ]
      if not runtimes:
        return 'N/A'
      return self._format_time(sum(runtimes))
    except Exception:
      return 'N/A'

  

  def _parse_time_str(self, tstr):
    """Parse a time string (HH:MM:SS, MM:SS or seconds) into seconds (float)."""
    try:
      if not tstr:
        return 0.0
      s = str(tstr).strip()
      parts = s.split(':')
      parts = [p.strip() for p in parts if p.strip()!='']
      if len(parts) == 1:
        return float(parts[0])
      if len(parts) == 2:
        first = float(parts[0])
        second = float(parts[1])
        try:
          minute_resolution = str(OV.GetParam('TimerPlus.time_resolution', 'minute')).lower() == 'minute'
        except Exception:
          minute_resolution = False
        if minute_resolution:
          return first * 3600.0 + second * 60.0
        return first * 60.0 + second
      if len(parts) >= 3:
        hours = float(parts[-3])
        minutes = float(parts[-2])
        secs = float(parts[-1])
        return hours * 3600.0 + minutes * 60.0 + secs
    except Exception:
      try:
        return float(re.sub(r'[^0-9.]', '', str(tstr)))
      except Exception:
        return 0.0

  def get_timing_edit_form(self):
    """Return HTML form for editing a molecule's work time."""
    try:
      # Only include saved molecules that are NOT the currently active molecule
      mols = [m for m in self.molecule_timings.keys() if m != self.current_molecule]
      if not mols:
        return "<div>No saved (non-active) molecules available to edit.</div>"
      # We'll return a small placeholder; the real controls are rendered in the edit page via html.Snippet
      return "<div><!-- edit form placeholder --></div>"
    except Exception as e:
      return "<div>Error generating edit form: %s</div>" % str(e)

  def update_history(self, mol_name, work_time_str, refine_time_str=None, idle_time_str=None, run_time_str=None, orig_mol_name=None, comment=None, update_timing=True):
    """Update stored timing values for `mol_name` and save to the database.

    If `orig_mol_name` is provided and differs, the existing entry is treated as a rename.
    """
    try:
      if not mol_name:
        return "No molecule specified"
      mol = str(mol_name).strip()
      if not mol:
        return "No molecule specified"

      orig = None
      try:
        if orig_mol_name is not None:
          o = str(orig_mol_name).strip()
          if o:
            orig = o
      except Exception:
        orig = None

      if not update_timing:
        target = orig or mol
        if target not in self.molecule_timings:
          return "No molecule selected"
        if comment is not None:
          self.molecule_timings[target]['comment'] = str(comment)
        self.save_timing_data([target])
        try:
          olx.html.Update()
        except Exception:
          pass
        return "Updated comment for %s" % target

      # Rename behavior: if user changed molecule name in edit popup,
      # move the original record key instead of creating a duplicate row.
      if orig and orig != mol and orig in self.molecule_timings:
        moved = self.molecule_timings.pop(orig)
        try:
          self._db().execute("UPDATE OR REPLACE timerplus_person SET name = ? WHERE name = ?", (mol, orig))
          self._db().commit()
        except Exception as e:
          print("TimerPlus: could not rename person timing: %s" % e)
        if mol not in self.molecule_timings:
          self.molecule_timings[mol] = moved
        else:
          try:
            for k, v in moved.items():
              self.molecule_timings[mol].setdefault(k, v)
          except Exception:
            pass

      work_secs = self._parse_time_str(work_time_str)
      refine_secs = self._parse_time_str(refine_time_str) if refine_time_str is not None and str(refine_time_str).strip() != '' else None
      idle_secs = self._parse_time_str(idle_time_str) if idle_time_str is not None and str(idle_time_str).strip() != '' else None
      run_secs = self._parse_time_str(run_time_str) if run_time_str is not None and str(run_time_str).strip() != '' else None
      if mol not in self.molecule_timings:
        if refine_secs is None:
          refine_secs = 0.0
        if idle_secs is None:
          idle_secs = 0.0
        if run_secs is None:
          run_secs = work_secs + refine_secs + idle_secs
        self.molecule_timings[mol] = {
          'total_work_time': work_secs,
          'total_refine_time': refine_secs,
          'total_idle_time': idle_secs,
          'total_run_time': run_secs,
          'comment': str(comment or ''),
          'manually_edited_times': True,
          'last_updated': datetime.now().isoformat()
        }
      else:
        rec = self.molecule_timings[mol]
        rec['total_work_time'] = work_secs
        if refine_secs is None:
          try:
            refine_secs = float(rec.get('total_refine_time', 0.0) or 0.0)
          except Exception:
            refine_secs = 0.0
        if idle_secs is None:
          try:
            idle_secs = float(rec.get('total_idle_time', 0.0) or 0.0)
          except Exception:
            idle_secs = 0.0
        rec['total_refine_time'] = refine_secs
        rec['total_idle_time'] = idle_secs
        if run_secs is None:
          run_secs = work_secs + refine_secs + idle_secs
        rec['total_run_time'] = run_secs
        rec['manually_edited_times'] = True
        if comment is not None:
          rec['comment'] = str(comment)
        rec['last_updated'] = datetime.now().isoformat()
      self.save_timing_data([mol])
      try:
        olx.html.Update()
      except Exception:
        pass
      return "Updated %s" % mol
    except Exception as e:
      return "Error updating history: %s" % str(e)

  def update_history_from_popup(self):
    """Read values from the edit popup controls (robust to naming) and update history."""
    try:
      # Try reading both qualified and bare control names for robustness
      mol_name = None
      for n in ('TimerPlus_history_edit.EDIT_MOL', 'EDIT_MOL'):
        try:
          v = olx.html.GetValue(n)
          if v:
            mol_name = v
            break
        except Exception:
          continue
      if not mol_name:
        try:
          mv = OV.GetVar('TIMER_MOL')
          if mv:
            mol_name = mv
        except Exception:
          pass
      work = None
      for n in ('TimerPlus_history_edit.EDIT_WORK', 'EDIT_WORK'):
        try:
          v = olx.html.GetValue(n)
          if v is not None:
            work = v
            break
        except Exception:
          continue
      if work is None or str(work).strip() == '':
        try:
          wv = OV.GetVar('TIMER_WORK')
          if wv is not None:
            work = wv
        except Exception:
          pass
      refine = None
      for n in ('TimerPlus_history_edit.EDIT_REFINE', 'EDIT_REFINE'):
        try:
          v = olx.html.GetValue(n)
          if v is not None:
            refine = v
            break
        except Exception:
          continue
      if refine is None or str(refine).strip() == '':
        try:
          rv = OV.GetVar('TIMER_REFINE')
          if rv is not None:
            refine = rv
        except Exception:
          pass

      idle = None
      for n in ('TimerPlus_history_edit.EDIT_IDLE', 'EDIT_IDLE'):
        try:
          v = olx.html.GetValue(n)
          if v is not None:
            idle = v
            break
        except Exception:
          continue
      if idle is None or str(idle).strip() == '':
        try:
          iv = OV.GetVar('TIMER_IDLE')
          if iv is not None:
            idle = iv
        except Exception:
          pass

      run = None
      for n in ('TimerPlus_history_edit.EDIT_RUN', 'EDIT_RUN'):
        try:
          v = olx.html.GetValue(n)
          if v is not None:
            run = v
            break
        except Exception:
          continue
      if run is None or str(run).strip() == '':
        try:
          tv = OV.GetVar('TIMER_RUN')
          if tv is not None:
            run = tv
        except Exception:
          pass
      comment = None
      for n in ('TimerPlus_history_edit.EDIT_COMMENT', 'EDIT_COMMENT'):
        try:
          v = olx.html.GetValue(n)
          if v is not None:
            comment = v
            break
        except Exception:
          continue
      if comment is None:
        try:
          comment = OV.GetVar('TIMER_COMMENT')
        except Exception:
          pass
      if not mol_name:
        return 'No molecule selected'
      timing_edit_state = OV.GetControlState('TimerPlus_history_edit.EDIT_TIMING_EDIT', check=False)
      update_timing = str(timing_edit_state).strip().lower() in ('true', '1', 'yes', 'y')
      if update_timing and work is None:
        return 'No work value'
      orig_mol = None
      try:
        ov = OV.GetVar('TIMER_ORIG_MOL')
        if ov:
          orig_mol = ov
      except Exception:
        pass
      if not orig_mol:
        try:
          ov = OV.GetVar('TIMER_MOL')
          if ov:
            orig_mol = ov
        except Exception:
          pass

      if not update_timing and orig_mol:
        # Locked fields are not saved, so a name typed there must not stick
        mol_name = orig_mol
      result = self.update_history(mol_name, work, refine, idle, run, orig_mol, comment, update_timing)
      try:
        OV.SetVar('TIMER_MOL', mol_name)
      except Exception:
        pass
      try:
        OV.SetVar('TIMER_ORIG_MOL', mol_name)
      except Exception:
        pass
      try:
        # Normalize the edit popup field to the saved value.
        self.set_edit_work(mol_name)
      except Exception:
        pass
      try:
        # Refresh the live timing values in the main UI as well.
        self.update_timer_vars(push_controls=True)
      except Exception:
        pass
      try:
        olx.html.Update()
      except Exception:
        pass
      return result
    except Exception as e:
      return 'Error reading popup values: %s' % str(e)

  def get_saved_molecules(self):
    """Return items string for saved (non-active) molecules suitable for gui/snippets input-combo-td."""
    try:
      mols = []
      for m in self.molecule_timings.keys():
        try:
          if m == self.current_molecule:
            continue
          if not m or str(m).strip() == '' or m == 'No structure loaded':
            continue
        except Exception:
          continue
        mols.append(m)
      # If there are no saved non-active molecules, fall back to including the current molecule
      if not mols and self.current_molecule and self.current_molecule != 'No structure loaded':
        mols = [self.current_molecule]
      items = ';'.join(["%s<-%s" % (m, m) for m in mols])
      return items
    except Exception:
      return ''

  def filter_history_display(self, search_term=""):
    """Filter history display by search term from the Olex2 input field.
    Reads TIMER_SEARCH variable which is populated by the native input field."""
    try:
      search_val = ""
      
      # Use parameter if provided
      if search_term:
        search_val = str(search_term).strip().lower()
      else:
        for control_name in ('TimerPlus_history.TIMER_SEARCH', 'TIMER_SEARCH'):
          try:
            val = olx.html.GetValue(control_name)
            if val is not None:
              search_val = str(val).strip().lower()
              break
          except Exception:
            pass
        if not search_val:
          try:
            val = OV.GetVar('TIMER_SEARCH')
            if val is not None:
              search_val = str(val).strip().lower()
          except Exception:
            pass
      
      self._history_search_term = search_val
      self.show_search_results()
    except Exception as e:
      pass

  def clear_history_filter(self):
    """Clear the history filter and show all structures."""
    try:
      self._history_search_term = ""
      for control_name in ('TimerPlus_history.TIMER_SEARCH', 'TIMER_SEARCH'):
        try:
          olx.html.SetValue(control_name, "")
        except Exception:
          pass
      try:
        OV.SetVar('TIMER_SEARCH', "")
      except Exception:
        pass
      self.show_search_results()
    except Exception:
      pass
  
  def get_filtered_history_popup(self):
    """Get formatted HTML table of timing history filtered by search term"""
    search_term = self._history_search_term.lower().strip()
    if not search_term:
      return "<tr><td colspan='10' align='center' style='text-align:center;'><font color='%s'>Enter a structure name above and click Search.</font></td></tr>" % self.muted_colour()

    self.check_and_switch_molecule(do_autosave=False)
    
    # Get current session times
    current_work = 0.0
    current_idle = 0.0
    current_total = 0.0
    
    if self.current_molecule and self.current_molecule != "No structure loaded" and self.current_start_time is not None:
      elapsed = time.time() - self.current_start_time
      idle = self._get_idle_seconds()
      current_work = max(0, elapsed - idle - self._get_session_refine_wall_time())
      current_idle = idle
      current_total = elapsed
    
    # Collect all molecules to display (including current even if not in history)
    molecules_to_show = {}
    
    # Add all saved molecules (skip empty or placeholder keys)
    for mol_name, data in self.molecule_timings.items():
      try:
        if not mol_name or str(mol_name).strip() == '' or mol_name == "No structure loaded":
          continue
      except Exception:
        continue
      updated = data.get('last_updated', 'Unknown')
      try:
        s = str(updated).strip()
        if s and s not in ('Unknown', 'Active Now'):
          dt = None
          try:
            dt = datetime.fromisoformat(s)
          except Exception:
            for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S'):
              try:
                dt = datetime.strptime(s, fmt)
                break
              except Exception:
                pass
          if dt is not None:
            updated = dt.strftime('%Y-%m-%d %H:%M:%S')
      except Exception:
        pass
      molecules_to_show[mol_name] = {
        'work': data.get('total_work_time', 0.0),
        'refine': data.get('total_refine_time', 0.0),
        'idle': data.get('total_idle_time', 0.0),
        'total': data.get('total_run_time', 0.0),
        'comment': data.get('comment', ''),
        'manually_edited_times': data.get('manually_edited_times', False),
        'updated': updated,
        'is_current': False
      }
    
    # Current session refine for display
    current_session_refine = self._session_refine_time

    # Add or update current molecule
    if self.current_molecule and self.current_molecule != "No structure loaded":
      if self.current_molecule in molecules_to_show:
        molecules_to_show[self.current_molecule]['work'] += current_work
        molecules_to_show[self.current_molecule]['refine'] += current_session_refine
        molecules_to_show[self.current_molecule]['idle'] += current_idle
        molecules_to_show[self.current_molecule]['total'] += current_total
        molecules_to_show[self.current_molecule]['updated'] = "Active Now"
        molecules_to_show[self.current_molecule]['is_current'] = True
      else:
        # Current molecule not in history yet, show it anyway
        molecules_to_show[self.current_molecule] = {
          'work': current_work,
          'refine': current_session_refine,
          'idle': current_idle,
          'total': current_total,
          'comment': '',
          'manually_edited_times': False,
          'updated': "Active Now",
          'is_current': True
        }
    
    if not molecules_to_show:
      return "<tr><td colspan='10' style='text-align:center;'>No timing data available.<br/>Load a structure to start tracking.</td></tr>"
    
    html_rows = []
    # Sort by current first, then by last updated
    sorted_molecules = sorted(
      molecules_to_show.items(),
      key=lambda x: (not x[1]['is_current'], x[1]['updated'] if x[1]['updated'] != "Active Now" else "9999"),
      reverse=True
    )
    
    total_count = len(sorted_molecules)
    
    # Apply search filter if search term is set
    sorted_molecules = [
      (name, data) for name, data in sorted_molecules
      if search_term in name.lower() or search_term in str(data.get('comment') or '').lower()
    ]
    if self._is_dark_theme():
      banner_bg = self._theme_colour('gui.html.table_group_header_colour', '#30363f')
      banner_fg = self._theme_colour('gui.html.link_colour', '#70a2ff')
    else:
      banner_bg, banner_fg = '#fff8dc', '#0066cc'
    html_rows.append(
      "<tr bgcolor='%s' style='font-weight: bold;'>" % banner_bg +
      "<td colspan='10' align='center' style='text-align:center; padding: 8px;'><font color='%s'><b>" % banner_fg +
      "Found %d of %d structures matching '%s'" % (len(sorted_molecules), total_count, search_term) +
      "</b></font></td></tr>"
    )
    if not sorted_molecules:
      html_rows.append(
        "<tr><td colspan='10' style='text-align:center;'>No structures found matching '%s'</td></tr>" % search_term
      )
    
    # Show ALL (no 5-item limit for popup)
    
    for mol_name, data in sorted_molecules:
      work_str = self._format_time(data['work'])
      total_work_str = self._format_time(data['work'] + data['refine'])
      refine_str = self._format_time(data['refine'])
      idle_str = self._format_time(data['idle'])
      wfn_str = self._get_wavefunction_time_str(mol_name, data)
      total_wfn_str = self._get_total_wavefunction_time_str(mol_name, data)
      
      # Highlight current molecule
      manually_edited = data.get('manually_edited_times', False)
      bg_color = self._row_bg_colour(manually_edited, data['is_current'])
      row_class = " class='timerplus-manually-edited'" if manually_edited else ""
      
      name_link = self._molecule_name_link(mol_name, close_search=True)
      edit_link = self._edit_history_link(mol_name)
      comment = html_lib.escape(str(data.get('comment') or ''))
      html_rows.append(
        "<tr%s style='background-color: %s;'>" % (row_class, bg_color) +
        "<td width='14%%' style='padding:6px;'>%s</td>" % name_link +
        "<td width='9%%' style='padding:6px; text-align:center;'>%s</td>" % total_work_str +
        "<td width='9%%' style='padding:6px; text-align:center;'>%s</td>" % work_str +
        "<td width='9%%' style='padding:6px; text-align:center;'>%s</td>" % refine_str +
        "<td width='9%%' style='padding:6px; text-align:center;'>%s</td>" % idle_str +
        "<td width='10%%' style='padding:6px; text-align:center;'>%s</td>" % wfn_str +
        "<td width='10%%' style='padding:6px; text-align:center;'>%s</td>" % total_wfn_str +
        "<td width='10%%' style='padding:6px; text-align:center;'>%s</td>" % data['updated'] +
        "<td width='20%%' style='padding:6px;'>%s</td>" % comment +
        "<td width='10%%' style='padding:6px; text-align:center;'>%s</td>" % edit_link +
        "</tr>"
      )
    
    return "\n".join(html_rows)

  def get_search_results_html(self):
    """Generate a dedicated search results section when searching."""
    # If no search term, return empty (hide search results section)
    if not self._history_search_term:
      return ""
    
    search_term = self._history_search_term.lower()
    
    try:
      molecules_dict = self._load_timing_data()
      if not molecules_dict:
        return ""
      
      molecules_to_show = {}
      for mol_name, data in molecules_dict.items():
        updated = "Active Now" if data.get('last_updated') == "Active Now" else "Never"
        is_current = (mol_name == self._current_molecule_name)
        
        try:
          if not updated or updated == "Never":
            try:
              s = data.get('last_updated')
              if s:
                dt = datetime.strptime(s, '%Y-%m-%d %H:%M:%S')
                updated = dt.strftime('%Y-%m-%d %H:%M:%S')
            except Exception:
              for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S'):
                try:
                  dt = datetime.strptime(s, fmt)
                  break
                except Exception:
                  pass
              if dt is not None:
                updated = dt.strftime('%Y-%m-%d %H:%M:%S')
        except Exception:
          pass
        
        molecules_to_show[mol_name] = {
          'work': data.get('total_work_time', 0.0),
          'refine': data.get('total_refine_time', 0.0),
          'idle': data.get('total_idle_time', 0.0),
          'total': data.get('total_run_time', 0.0),
          'comment': data.get('comment', ''),
          'wfn': data.get('wave_function_time', {}),
          'manually_edited_times': data.get('manually_edited_times', False),
          'updated': updated,
          'is_current': is_current
        }
      
      # Sort by current first, then by last updated
      sorted_molecules = sorted(
        molecules_to_show.items(),
        key=lambda x: (not x[1]['is_current'], x[1]['updated'] if x[1]['updated'] != "Active Now" else "9999"),
        reverse=True
      )
      
      # FILTER: Only keep molecules matching search term
      filtered = [
        (name, data) for name, data in sorted_molecules 
        if search_term in name.lower() or search_term in str(data.get('comment') or '').lower()
      ]
      
      if not filtered:
        return (
          "<h3 style='margin-top: 15px;'><font color='%s'>🔍 Search Results</font></h3>" % self.error_colour() +
          "<table style='border-collapse: collapse; width: 100%%; background-color: %s;'>" % self._theme_colour('gui.html.table_bg_colour', '#f9f9f9') +
          "<tr><td colspan='9' align='center' style='text-align:center; padding: 15px;'><font color='%s'>" % self.error_colour() +
          "No structures found matching '<b>%s</b>'</font></td></tr></table>" % search_term
        )
      
      # Build search results HTML
      html = (
        "<h3 style='margin-top: 15px;'><font color='%s'>🔍 Search Results</font></h3>" % self._theme_colour('gui.html.link_colour', '#0066cc') +
        "<p style='font-size: 11px; margin: 5px 0;'><font color='%s'>" % self._theme_colour('gui.html.link_colour', '#0066cc') +
        "Found <b>%d</b> structure(s) matching '<b>%s</b>'</font></p>" % (len(filtered), search_term) +
        "<table style='border-collapse: collapse; width: 100%%; background-color: %s;'>" % self._theme_colour('gui.html.table_bg_colour', '#f9f9f9') +
        "<tr bgcolor='%s'>" % self._theme_colour('gui.html.table_firstcol_colour', '#dedede') +
        "<th style='padding: 8px; text-align: left;'>Molecule Name</th>" +
        "<th style='padding: 8px; text-align: center;'>Work Time</th>" +
        "<th style='padding: 8px; text-align: center;'>Model Time</th>" +
        "<th style='padding: 8px; text-align: center;'>Refine Time</th>" +
        "<th style='padding: 8px; text-align: center;'>Idle Time</th>" +
        "<th style='padding: 8px; text-align: center;'>WFN</th>" +
        "<th style='padding: 8px; text-align: center;'>Total WFN</th>" +
        "<th style='padding: 8px; text-align: center;'>Last Updated</th>" +
        "<th style='padding: 8px; text-align: center;'>Edit</th></tr>"
      )
      
      # Add filtered rows
      for mol_name, data in filtered:
        work_str = self._format_time(data['work'])
        total_work_str = self._format_time(data['work'] + data['refine'])
        refine_str = self._format_time(data['refine'])
        idle_str = self._format_time(data['idle'])
        wfn_str = self._get_wavefunction_time_str(mol_name, data)
        total_wfn_str = self._get_total_wavefunction_time_str(mol_name, data)
        
        # Highlight current molecule
        manually_edited = data.get('manually_edited_times', False)
        bg_color = self._row_bg_colour(manually_edited, data['is_current'])
        row_class = " class='timerplus-manually-edited'" if manually_edited else ""
        
        edit_link = self._edit_history_link(mol_name)
        name_link = self._molecule_name_link(mol_name, close_search=True)
        html += (
          "<tr%s style='background-color: %s; border: 1px solid #bdc3c7;'>" % (row_class, bg_color) +
          "<td style='padding: 8px; width: 15%%;'>%s</td>" % name_link +
          "<td style='padding: 8px; text-align: center; width: 9%%;'>%s</td>" % total_work_str +
          "<td style='padding: 8px; text-align: center; width: 9%%;'>%s</td>" % work_str +
          "<td style='padding: 8px; text-align: center; width: 9%%;'>%s</td>" % refine_str +
          "<td style='padding: 8px; text-align: center; width: 9%%;'>%s</td>" % idle_str +
          "<td style='padding: 8px; text-align: center; width: 12%%;'>%s</td>" % wfn_str +
          "<td style='padding: 8px; text-align: center; width: 12%%;'>%s</td>" % total_wfn_str +
          "<td style='padding: 8px; text-align: center; width: 12%%;'>%s</td>" % data['updated'] +
          "<td style='padding: 8px; text-align: center; width: 13%%;'>%s</td></tr>" % edit_link
        )
      
      html += "</table><br>"
      return html
      
    except Exception as e:
      return ""

  def set_edit_work(self, mol_name):
    """Set all edit time input values for a given molecule name via olx.html.SetValue."""
    try:
      if not mol_name:
        return ''
      mol = str(mol_name)
      rec = self.molecule_timings.get(mol, {})
      work_val = self._format_time(float(rec.get('total_work_time', 0.0) or 0.0))
      refine_val = self._format_time(float(rec.get('total_refine_time', 0.0) or 0.0))
      idle_val = self._format_time(float(rec.get('total_idle_time', 0.0) or 0.0))
      run_val = self._format_time(float(rec.get('total_run_time', 0.0) or 0.0))
      comment_val = str(rec.get('comment', '') or '')
      try:
        try:
          olx.html.SetValue('TimerPlus_history_edit.EDIT_WORK', work_val)
        except Exception:
          pass
        try:
          olx.html.SetValue('EDIT_WORK', work_val)
        except Exception:
          pass
        try:
          olx.html.SetValue('TimerPlus_history_edit.EDIT_REFINE', refine_val)
        except Exception:
          pass
        try:
          olx.html.SetValue('EDIT_REFINE', refine_val)
        except Exception:
          pass
        try:
          olx.html.SetValue('TimerPlus_history_edit.EDIT_IDLE', idle_val)
        except Exception:
          pass
        try:
          olx.html.SetValue('EDIT_IDLE', idle_val)
        except Exception:
          pass
        try:
          olx.html.SetValue('TimerPlus_history_edit.EDIT_RUN', run_val)
        except Exception:
          pass
        try:
          olx.html.SetValue('EDIT_RUN', run_val)
        except Exception:
          pass
        try:
          olx.html.SetValue('TimerPlus_history_edit.EDIT_COMMENT', comment_val)
        except Exception:
          pass
        try:
          olx.html.SetValue('EDIT_COMMENT', comment_val)
        except Exception:
          pass
      except Exception:
        pass
    except Exception:
      pass
    return ''

  def get_work_time_for_dataset(self, dataset_name):
    """Return formatted HH:MM:SS work time for a named dataset from the database, or '' if unavailable."""
    try:
      rec = self.molecule_timings.get(dataset_name)
      if rec is None:
        return ''
      secs = float(rec.get('total_work_time', 0.0))
      return self._format_time(secs)
    except Exception:
      return ''
  

TimerPlus_instance = TimerPlus()
mol = TimerPlus_instance.current_molecule
  
def get_sNum_and_path():
  """Return a stable, globally unique identifier for the current structure."""
  if olx.IsFileType("ires") == 'true':
    sNum = OV.ModelSrc()
  else:
    sNum = olx.xf.DataName(int(olx.xf.CurrentData()))
  # Combine with the directory to make it globally unique
  directory = os.path.normpath(OV.FilePath())
  return sNum, directory  
  
