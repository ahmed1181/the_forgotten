"""SKY CANYON, the second arcade cabinet at the gas station: starts and watches the game's own process."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


class Cabinet:
    """One sitting at the machine. poll() -> None while it runs, then its exit code."""

    def __init__(self, rect):
        self.proc = subprocess.Popen([sys.executable, os.path.join(HERE, "run_in_cabinet.py"), *(str(int(v)) for v in rect)],
                                     cwd=HERE)

    def poll(self):
        return self.proc.poll()

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
