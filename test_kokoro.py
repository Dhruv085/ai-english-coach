import sys
import traceback

try:
    from kokoro import KPipeline
except ImportError as e:
    print("Import error:")
    traceback.print_exc()
