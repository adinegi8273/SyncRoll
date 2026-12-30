"""Starts the API, the ERP worker and the simulated ERP together.

Press Ctrl+C to stop all three.
"""

import subprocess
import sys
import time


COMMANDS = [
    [sys.executable, "-m", "uvicorn", "backend.app.main:app"],
    [sys.executable, "-m", "backend.erp_simulator"],
    [sys.executable, "-m", "backend.app.worker"],
]


def main():

    processes = [subprocess.Popen(command) for command in COMMANDS]

    print("Web app:  http://127.0.0.1:8000/app/")
    print("API docs: http://127.0.0.1:8000/docs")

    try:
        while all(process.poll() is None for process in processes):
            time.sleep(1)

        print("One of the programs stopped, so the others stop too.")

    except KeyboardInterrupt:
        pass

    finally:
        for process in processes:
            process.terminate()

        for process in processes:
            process.wait()


if __name__ == "__main__":
    main()
