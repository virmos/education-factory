"""Task timing must distinguish active work from wall-clock elapsed time."""
import json
from pathlib import Path
import subprocess


def run_clock(script):
    source = (Path(__file__).resolve().parents[2] / 'web/task-clock.js').read_text()
    program = f"""
      const module = await import('data:text/javascript,' + encodeURIComponent({json.dumps(source)}));
      {script}
    """
    result = subprocess.run(['node', '--input-type=module', '-e', program], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def test_hidden_tab_time_is_elapsed_but_not_active():
    result = run_clock("""
      let tick = 0, wall = 1000, visible = true;
      const clock = module.createTaskClock({now: () => tick, wallNow: () => wall, isVisible: () => visible});
      clock.start('review');
      tick = 150; wall = 1150; visible = false; clock.visibilityChanged();
      tick = 1150; wall = 2150; visible = true; clock.visibilityChanged();
      tick = 1300; wall = 2300;
      console.log(JSON.stringify(clock.finish('review')));
    """)
    assert result == {'active_ms': 300, 'elapsed_ms': 1300}


def test_start_is_idempotent_and_missing_finish_is_null():
    result = run_clock("""
      let tick = 0, wall = 0;
      const clock = module.createTaskClock({now: () => tick, wallNow: () => wall, isVisible: () => true});
      console.log(JSON.stringify({first: clock.start('x'), second: clock.start('x'), missing: clock.finish('y')}));
    """)
    assert result == {'first': True, 'second': False, 'missing': None}


def test_elapsed_envelopes_active_when_clock_rounding_differs():
    result = run_clock("""
      let tick = 0, wall = 1000;
      const clock = module.createTaskClock({now: () => tick, wallNow: () => wall, isVisible: () => true});
      clock.start('review'); tick = 1000.6; wall = 2000.4;
      console.log(JSON.stringify(clock.finish('review')));
    """)
    assert result['active_ms'] == 1001 and result['elapsed_ms'] >= result['active_ms']
