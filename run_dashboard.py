"""Run the XInput recorder dashboard until Ctrl-C.

Usage:
    python run_dashboard.py              # record slot 0 at 1000 Hz + dashboard
    python run_dashboard.py --user 1     # controller on slot 1
    python run_dashboard.py --no-record  # dashboard only, no CSV

Open http://127.0.0.1:8765/ in a browser. Press Ctrl-C here to stop.
"""
import argparse
import threading
import time

from xinput_recorder.dashboard import DashboardServer
from xinput_recorder.recorder import ControllerRecorder


def main():
    p = argparse.ArgumentParser(description="Live XInput controller dashboard (runs until Ctrl-C)")
    p.add_argument("--user", type=int, default=0, help="XInput slot 0..3")
    p.add_argument("--hz", type=int, default=1000, help="sampling rate")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--out", default=None, help="CSV path (default: auto temp)")
    p.add_argument("--no-record", action="store_true", help="dashboard only, no CSV")
    args = p.parse_args()

    dash = DashboardServer(host=args.host, port=args.port)
    dash.start()
    print(f"Dashboard: http://{args.host}:{dash.port}/", flush=True)
    print("Press Ctrl-C to stop.", flush=True)

    try:
        if args.no_record:
            # Lightweight mode: poll and publish without writing CSV.
            from xinput_recorder import xinput
            src = xinput.create_source(args.user)
            while True:
                dash.publish(src.poll())
                time.sleep(1 / 60)
        else:
            with ControllerRecorder(hz=args.hz, user_index=args.user, out=args.out) as rec:
                rec.add_subscriber(dash)
                print(f"Recording slot {args.user} at {args.hz} Hz -> {rec.out_path}", flush=True)
                threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        dash.stop()
        print("Stopped.", flush=True)


if __name__ == "__main__":
    main()
