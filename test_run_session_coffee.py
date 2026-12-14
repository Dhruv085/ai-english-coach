import logging
import threading
import sys
import traceback

sys.stdout.reconfigure(encoding='utf-8')

from main import run_session

if __name__ == '__main__':
    try:
        run_session("coffee_shop", "intermediate")
    except Exception as e:
        print("EXCEPTION CAUGHT:")
        traceback.print_exc()
