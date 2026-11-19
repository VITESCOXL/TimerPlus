"""TimerPlus run timing, checked inside a running Olex2 with olex2.refine.

In the Olex2 console:
  py.Run 'C:/Users/Horst/Dropbox/Olex2-1.5-dev/util/pyUtil/PluginLib/plugin-TimerPlus/tests/olex2_check_runs.py'

Copies the sucrose sample to a temporary folder and refines it there three
times with olex2.refine (3, 10 and 30 cycles), each time reporting the wall
time of the run against what TimerPlus booked as work, idle and refine.
It also reports whether TimerPlus's activity sampler (olx.Schedule) fired
while a refinement was running. Afterwards the test structure is removed
from the TimerPlus tables, and the structure that was open is opened again.
Nothing in your own structure folders is touched.
"""
import os
import sys
import time
import shutil
import tempfile

import olex
from olexFunctions import OV


def _model_in(folder):
  best, best_size = None, -1
  for root, dirs, files in os.walk(folder):
    for f in files:
      if os.path.splitext(f)[1].lower() in ('.res', '.ins'):
        p = os.path.join(root, f)
        if os.path.getsize(p) > best_size:
          best, best_size = p, os.path.getsize(p)
  return best


def _forget(tp, mol):
  """Remove the test structure from TimerPlus's own tables."""
  if mol in tp.molecule_timings:
    del tp.molecule_timings[mol]
    tp.save_timing_data()
  conn = tp._db()
  conn.execute("DELETE FROM timerplus_person WHERE name = ?", (mol,))
  conn.commit()


def main():
  tpmod = sys.modules.get('TimerPlus')
  if tpmod is None:
    print("TimerPlus check: the TimerPlus plugin is not loaded")
    return
  tp = tpmod.TimerPlus_instance
  from RunPrg import LM
  core = getattr(LM, 'whole_runs', False)
  listening = tp is not None and tp._on_run_start in LM.onStart_listeners
  print("TimerPlus check: Olex2 announces whole runs %s, TimerPlus listening %s" % (core, listening))
  if not (core and listening):
    print("TimerPlus check: Olex2 or TimerPlus is older than the code on disk; restart Olex2")
    return

  previous = OV.FileFull() if OV.FileName() else ''
  src = os.path.join(OV.BaseDir(), 'sample_data', 'sucrose')
  if not os.path.isdir(src):
    src = os.path.join(OV.BaseDir(), 'samples', 'sucrose')
  work_dir = tempfile.mkdtemp(prefix='timerplus_check_')
  shutil.copytree(src, os.path.join(work_dir, 'sucrose'))
  model = _model_in(work_dir)
  olex.m("@reap '%s'" % model.replace('\\', '/'))
  tp.check_and_switch_molecule(do_autosave=False)
  mol = tp.current_molecule
  print("TimerPlus check: refining %s (TimerPlus key '%s') in %s" % (
    os.path.basename(model), mol, work_dir))

  samples = []
  plain_sampler = tp._sample_pointer_activity

  def counting_sampler():
    samples.append(tp._refine_active)
    return plain_sampler()
  tp._sample_pointer_activity = counting_sampler

  program = OV.GetParam('snum.refinement.program')
  cycles = OV.GetParam('snum.refinement.max_cycles')
  rows = []
  try:
    OV.SetParam('snum.refinement.program', 'olex2.refine')
    for n in (3, 10, 30):
      OV.SetParam('snum.refinement.max_cycles', n)
      before = (tp.get_work_time(), tp.get_idle_time(), tp.get_refine_time())
      del samples[:]
      t0 = time.time()
      olex.m("spy.refine.do_refine")
      wall = time.time() - t0
      after = (tp.get_work_time(), tp.get_idle_time(), tp.get_refine_time())
      d = [a - b for a, b in zip(after, before)]
      rows.append((n, wall, d[0], d[1], d[2], sum(samples), tp._refine_active, LM._current_run is not None))
  finally:
    del tp._sample_pointer_activity  # back to the class's own method
    OV.SetParam('snum.refinement.program', program)
    OV.SetParam('snum.refinement.max_cycles', cycles)

  print("TimerPlus check: olex2.refine, seconds")
  print("  cycles   wall   +work  +idle  +refine  samples-during-run  still-active  run-open")
  ok = True
  for n, wall, dw, di, dr, during, active, run_open in rows:
    print("  %6d %6.1f %7.1f %6.1f %8.1f %19d %13s %9s" % (n, wall, dw, di, dr, during, active, run_open))
    # refine within a second of the wall time (do_refine's Z-score step and
    # the GUI update afterwards are outside the run); no idle; run ended
    if abs(dr - wall) > max(1.5, 0.1 * wall) or di > 0.5 or active or run_open:
      ok = False
  print("TimerPlus check: %s" % ("OK" if ok else "NOT OK -- see the table above"))

  # reopen first: switching away saves the test structure once more
  if previous and os.path.exists(previous):
    olex.m("@reap '%s'" % previous.replace('\\', '/'))
    tp.check_and_switch_molecule(do_autosave=False)
    _forget(tp, mol)
    shutil.rmtree(work_dir, ignore_errors=True)
  else:
    _forget(tp, mol)
    print("TimerPlus check: no structure was open before; %s stays open from %s" % (
      os.path.basename(model), work_dir))


main()
