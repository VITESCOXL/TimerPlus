"""Time accounting of TimerPlus, outside Olex2, on a fake clock.

Olex2 (olx, olex, olexFunctions, PluginTools, userDictionaries, RunPrg)
is stubbed; the clock, the time of the last user input and whether Olex2
is the active window are set by each test. The activity sampler is driven
the way olx.Schedule drives it, every `_activity_interval` seconds, except
while a "blocking" run holds Olex2's main thread.

The rules these tests pin down:
  * work   = Olex2 in front and input within the last `idle_grace` seconds
  * refine = a refinement or solution is running (never work, never idle)
  * idle   = everything else
  * work + refine + idle = the time the structure was open
"""

import os
import sys
import sqlite3
import tempfile
import time as real_time
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)


class Clock(object):
  def __init__(self):
    self.t = 1700000000.0

  def time(self):
    return self.t

  def advance(self, seconds):
    self.t += seconds


CLOCK = Clock()
STATE = {
  'model': 'mol_a',        # OV.ModelSrc(): the structure that is open
  'folder': tempfile.gettempdir(),
  'conn': None,            # sqlite connection standing in for olex2.sqlite
  'foreground': True,      # Olex2 is the active window
  'last_input': None,      # time.time() of the last keyboard/mouse input
  'run_body': None,        # what a refinement/solution does while it runs
}


def _core_runprg_path():
  """PyToolLib/RunPrg.py of the Olex2 tree: $OLEX2_DIR, else the tree this
  plugin is junctioned into, else Olex2-1.5-dev next to olex2_dev_bits."""
  candidates = []
  if os.environ.get('OLEX2_DIR'):
    candidates.append(os.environ['OLEX2_DIR'])
  d = HERE
  while os.path.dirname(d) != d:
    d = os.path.dirname(d)
    candidates.append(d)
  candidates.append(os.path.join(os.path.dirname(PLUGIN), '..', '..', 'Olex2-1.5-dev'))
  for base in candidates:
    p = os.path.join(base, 'util', 'pyUtil', 'PyToolLib', 'RunPrg.py')
    if os.path.exists(p):
      return os.path.normpath(p)
  raise RuntimeError("Olex2's RunPrg.py not found; set OLEX2_DIR")


def core_listener_manager():
  """The ListenerManager class from Olex2's RunPrg.py, without importing
  the rest of RunPrg (which needs a running Olex2)."""
  import ast
  path = _core_runprg_path()
  with open(path, encoding='utf-8') as f:
    tree = ast.parse(f.read(), path)
  node = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'ListenerManager'][0]
  from contextlib import contextmanager
  ns = {'contextmanager': contextmanager, 'sys': sys, '__name__': 'RunPrg'}
  exec(compile(ast.Module(body=[node], type_ignores=[]), path, 'exec'), ns)
  return ns['ListenerManager']


def _install_stubs():
  olx = types.ModuleType('olx')
  olx.Schedule = lambda delay, cmd: None
  olx.FileChangeListeners = []
  olx.IsFileType = lambda t: 'true' if t == 'ires' else 'false'
  olx.GetMouseX = lambda: 0
  olx.GetMouseY = lambda: 0
  olx.GetWindowSize = lambda w: '0,0,100,100'
  olx.html = types.SimpleNamespace(Update=lambda *a: None)
  olx.xf = types.SimpleNamespace(CurrentData=lambda: 0, DataName=lambda i: STATE['model'])
  sys.modules['olx'] = olx

  olex = types.ModuleType('olex')
  olex.m = lambda *a: None
  sys.modules['olex'] = olex

  olex_gui = types.ModuleType('olex_gui')
  olex_gui.ResetIdleTime = lambda: None
  sys.modules['olex_gui'] = olex_gui

  class OlexFunctions(object):
    _vars = {}
    _params = {}

    def DataDir(self):
      return STATE['folder']

    def SetVar(self, name, value):
      self._vars[name] = value

    def GetVar(self, name, default=None):
      return self._vars.get(name, default)

    def GetParam(self, name, default=None):
      return self._params.get(name, default)

    def SetParam(self, name, value):
      self._params[name] = value

    def SetControlValue(self, name, value):
      pass

    def registerFunction(self, *args, **kwargs):
      pass

    def ModelSrc(self):
      return STATE['model']

    def FilePath(self):
      return STATE['folder']

    def FileFull(self):
      return os.path.join(STATE['folder'], STATE['model'] + '.res')

    def IsPopup(self, name):
      return False

  olexFunctions = types.ModuleType('olexFunctions')
  olexFunctions.OlexFunctions = OlexFunctions
  sys.modules['olexFunctions'] = olexFunctions

  class PluginTools(object):
    def deal_with_phil(self, operation=None):
      pass

    def setup_gui(self):
      pass

  PluginToolsMod = types.ModuleType('PluginTools')
  PluginToolsMod.PluginTools = PluginTools
  sys.modules['PluginTools'] = PluginToolsMod

  class DBConnection(object):
    def __init__(self):
      self.conn = STATE['conn']

  userDictionaries = types.ModuleType('userDictionaries')
  userDictionaries.DBConnection = DBConnection
  sys.modules['userDictionaries'] = userDictionaries

  # RunPrg itself needs all of Olex2; its ListenerManager is the real one.
  LM = core_listener_manager()()

  class RunPrg(object):
    def startRun(self):
      LM.startRun(self)

    def endRun(self):
      LM.endRun(self)

  class RunRefinementPrg(RunPrg):
    def run(self):
      with LM.whole_run(self):
        return STATE['run_body'](self)

  class RunSolutionPrg(RunPrg):
    def run(self):
      with LM.whole_run(self):
        return STATE['run_body'](self)

  RunPrgMod = types.ModuleType('RunPrg')
  RunPrgMod.LM = LM
  RunPrgMod.RunPrg = RunPrg
  RunPrgMod.RunRefinementPrg = RunRefinementPrg
  RunPrgMod.RunSolutionPrg = RunSolutionPrg
  sys.modules['RunPrg'] = RunPrgMod


_install_stubs()
STATE['conn'] = sqlite3.connect(':memory:')
if PLUGIN not in sys.path:
  sys.path.insert(0, PLUGIN)
import TimerPlus as TP  # noqa: E402  (the stubs must be in place first)
from RunPrg import RunRefinementPrg, RunSolutionPrg  # noqa: E402  (the stub)

# The plugin reads time.time() and time.strftime() through its `time` module
TP.time = types.SimpleNamespace(time=CLOCK.time, strftime=real_time.strftime)

def _retire(tp):
  """Detach an instance so that its __del__ (which saves) has nothing to do
  when the interpreter shuts down."""
  if tp is None:
    return
  tp._unregister_refine_timing()
  tp._activity_tracking_active = False
  tp.current_molecule = None


_retire(TP.TimerPlus_instance)  # the one the module makes on import

# One sampling step of the tests' tolerance: GetLastInputInfo only gives the
# latest input, so a return to the keyboard is seen at the next sample.
SLACK = 15


class TimingTestCase(unittest.TestCase):

  def setUp(self):
    STATE['conn'] = sqlite3.connect(':memory:')
    TP.TimerPlus._db_table_ready = False
    STATE['model'] = 'mol_a'
    STATE['foreground'] = True
    STATE['last_input'] = CLOCK.time()
    STATE['run_body'] = None
    patches = [
      mock.patch.object(TP.TimerPlus, '_get_user_info', return_value={}),
      mock.patch.object(TP.TimerPlus, '_olex2_is_foreground', lambda self: STATE['foreground']),
      mock.patch.object(TP.TimerPlus, '_last_input_time', lambda self: STATE['last_input']),
    ]
    for p in patches:
      p.start()
      self.addCleanup(p.stop)
    self.tp = TP.TimerPlus()
    self.addCleanup(_retire, self.tp)
    self.step = self.tp._activity_interval

  # -- driving the plugin ------------------------------------------------

  def sample(self):
    """What olx.Schedule does every `_activity_interval` seconds."""
    self.tp._track_mouse_activity()

  def work(self, seconds):
    """The user works in Olex2 (input all the time)."""
    for _ in range(int(seconds // self.step)):
      STATE['last_input'] = CLOCK.time()
      CLOCK.advance(self.step)
      STATE['last_input'] = CLOCK.time()
      self.sample()

  def away(self, seconds):
    """Nobody touches the computer."""
    for _ in range(int(seconds // self.step)):
      CLOCK.advance(self.step)
      self.sample()

  def elsewhere(self, seconds):
    """The user works in another program; Olex2 is in the background."""
    STATE['foreground'] = False
    self.work(seconds)
    STATE['foreground'] = True

  def blocking_refinement(self, seconds):
    """A run that holds Olex2's main thread: no samples until it ends."""
    STATE['run_body'] = lambda prg: CLOCK.advance(seconds)
    RunRefinementPrg().run()

  def refinement_while_sampling(self, seconds, during=None):
    """A run during which olx.Schedule keeps firing and nobody is at the
    computer (a long NoSpherA2 wavefunction calculation). `during(t)` is
    called after every sample with the seconds since the run started."""
    def body(prg):
      t = 0
      while t < seconds:
        CLOCK.advance(self.step)
        t += self.step
        self.sample()
        if during:
          during(t)
    STATE['run_body'] = body
    RunRefinementPrg().run()

  def totals(self, mol='mol_a'):
    """Save, then return (work, idle, refine, run) of `mol` in seconds."""
    self.tp.save_current_molecule_timing()
    rec = self.tp.molecule_timings[mol]
    return (rec['total_work_time'], rec['total_idle_time'],
            rec['total_refine_time'], rec['total_run_time'])

  def assertTotals(self, mol, work, idle, refine, delta=SLACK):
    w, i, r, run = self.totals(mol)
    msg = 'work %.0f, idle %.0f, refine %.0f, run %.0f' % (w, i, r, run)
    self.assertAlmostEqual(w, work, delta=delta, msg=msg)
    self.assertAlmostEqual(i, idle, delta=delta, msg=msg)
    self.assertAlmostEqual(r, refine, delta=delta, msg=msg)
    self.assertAlmostEqual(w + i + r, run, delta=1, msg='shares do not add up: ' + msg)


class WorkAndIdleTests(TimingTestCase):

  def test_steady_work(self):
    self.work(1800)
    self.assertTotals('mol_a', work=1800, idle=0, refine=0)

  def test_away_counts_as_idle_after_the_grace_period(self):
    grace = self.tp._idle_grace
    self.work(300)
    self.away(1200)
    self.work(300)
    self.assertTotals('mol_a', work=600 + grace, idle=1200 - grace, refine=0)

  def test_input_in_another_program_is_idle(self):
    grace = self.tp._idle_grace
    self.work(120)
    self.elsewhere(600)
    self.work(120)
    self.assertTotals('mol_a', work=240 + grace, idle=600 - grace, refine=0)

  def test_switching_structure_books_time_to_each(self):
    self.work(300)
    STATE['model'] = 'mol_b'
    self.work(180)
    self.assertTotals('mol_a', work=300, idle=0, refine=0)
    self.assertTotals('mol_b', work=180, idle=0, refine=0)


class RunTests(TimingTestCase):

  def test_blocking_refinement_is_refine_time(self):
    self.work(120)
    self.blocking_refinement(3600)
    self.work(120)
    self.assertTotals('mol_a', work=240, idle=0, refine=3600)

  def test_long_run_with_saves_during_it_is_refine_time(self):
    # The autosave every minute during the run used to book the run as
    # work, and after 30 min a 'stale run' guard turned the rest into idle.
    self.work(120)
    self.refinement_while_sampling(2 * 3600)
    self.work(120)
    self.assertTotals('mol_a', work=240, idle=0, refine=2 * 3600)

  def test_panel_during_a_run_shows_refine_growing_not_work(self):
    self.work(120)
    seen = {}

    def during(t):
      if t in (600, 1800):
        seen[t] = (self.tp.get_work_time(), self.tp.get_refine_time())
    self.refinement_while_sampling(3600, during)
    work_600, refine_600 = seen[600]
    work_1800, refine_1800 = seen[1800]
    self.assertAlmostEqual(work_600, 120, delta=SLACK)
    self.assertAlmostEqual(work_1800, 120, delta=SLACK)
    self.assertAlmostEqual(refine_600, 600, delta=SLACK)
    self.assertAlmostEqual(refine_1800, 1800, delta=SLACK)

  def test_away_after_a_run_is_idle_after_the_grace_period(self):
    grace = self.tp._idle_grace
    self.work(120)
    self.blocking_refinement(600)
    self.away(1200)
    self.assertTotals('mol_a', work=120 + grace, idle=1200 - grace, refine=600)

  def test_solution_that_stops_early_ends_the_run(self):
    # RunSolutionPrg.run calls startRun and can then return without endRun;
    # that used to leave idle counting switched off for good.
    grace = self.tp._idle_grace

    def stops_early(prg):
      prg.startRun()
      CLOCK.advance(5)
      return
    STATE['run_body'] = stops_early
    self.work(60)
    RunSolutionPrg().run()
    self.away(600)
    self.assertFalse(self.tp._refine_active)
    self.assertTotals('mol_a', work=60 + grace, idle=600 - grace, refine=5)

  def test_nosphera2_wavefunctions_count_as_refine(self):
    # A HAR alternates wavefunction calculations (Olex2 stays responsive,
    # so the sampler fires) with refinements, each in its own
    # startRun/endRun. All of it is one run.
    def har(prg):
      for cycle in range(3):
        for _ in range(60):  # 600 s wavefunction, nobody at the computer
          CLOCK.advance(self.step)
          self.sample()
        prg.startRun()
        CLOCK.advance(60)  # refinement step, blocking
        prg.endRun()
    STATE['run_body'] = har
    self.work(120)
    RunRefinementPrg().run()
    self.work(120)
    self.assertTotals('mol_a', work=240, idle=0, refine=3 * 660)

  def test_run_that_raises_ends_the_run(self):
    def crashes(prg):
      CLOCK.advance(30)
      raise RuntimeError('refinement crashed')
    STATE['run_body'] = crashes
    self.work(60)
    with self.assertRaises(RuntimeError):
      RunRefinementPrg().run()
    self.assertFalse(self.tp._refine_active)
    self.work(60)
    self.assertTotals('mol_a', work=120, idle=0, refine=30)

  def test_person_table_matches_the_structure_totals(self):
    self.work(120)
    self.refinement_while_sampling(1800)
    self.away(600)
    w, i, r, run = self.totals('mol_a')
    row = STATE['conn'].execute(
      "SELECT SUM(work), SUM(idle), SUM(refine), SUM(run) FROM timerplus_person "
      "WHERE name = 'mol_a'").fetchone()
    for got, want in zip(row, (w, i, r, run)):
      self.assertAlmostEqual(got, want, delta=1)


class ListenerTests(TimingTestCase):

  def test_a_newer_instance_replaces_the_older_one(self):
    # what happens when Olex2 reloads the plugin
    newer = TP.TimerPlus()
    self.addCleanup(_retire, newer)
    STATE['run_body'] = lambda prg: CLOCK.advance(100)
    RunRefinementPrg().run()
    self.assertAlmostEqual(newer._get_session_refine_wall_time(), 100, delta=1)
    self.assertEqual(self.tp._get_session_refine_wall_time(), 0)

  def test_nested_runs_are_counted_once(self):
    def outer(prg):
      CLOCK.advance(50)
      STATE['run_body'] = lambda p: CLOCK.advance(20)
      RunRefinementPrg().run()
      CLOCK.advance(30)
    STATE['run_body'] = outer
    RunRefinementPrg().run()
    self.assertAlmostEqual(self.tp._get_session_refine_wall_time(), 100, delta=1)
    self.assertFalse(self.tp._refine_active)


class OldOlex2Tests(unittest.TestCase):
  """In an Olex2 without the RunPrg change TimerPlus says so and stays off."""

  def load_plugin_with(self, lm):
    import importlib.util
    import io
    from contextlib import redirect_stdout
    runprg = sys.modules['RunPrg']
    saved = runprg.LM
    runprg.LM = lm
    self.addCleanup(setattr, runprg, 'LM', saved)
    spec = importlib.util.spec_from_file_location(
      'TimerPlus_in_old_olex2', os.path.join(PLUGIN, 'TimerPlus.py'))
    module = importlib.util.module_from_spec(spec)
    out = io.StringIO()
    with redirect_stdout(out):
      spec.loader.exec_module(module)
    return module, out.getvalue()

  def test_switched_off_with_a_message(self):
    class OldListenerManager(object):  # what RunPrg had before
      def register_listener(self, listener, event):
        raise AssertionError('TimerPlus must not register in an old Olex2')
    module, printed = self.load_plugin_with(OldListenerManager())
    self.assertIsNone(module.TimerPlus_instance)
    self.assertIn('needs a newer version of Olex2', printed)

  def test_switched_off_without_runprg(self):
    module, printed = self.load_plugin_with(None)
    self.assertIsNone(module.TimerPlus_instance)
    self.assertIn('needs a newer version of Olex2', printed)


if __name__ == '__main__':
  unittest.main()
