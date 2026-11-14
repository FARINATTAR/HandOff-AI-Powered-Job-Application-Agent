"""HandOff - AI-Powered Job Application Agent.

Entry point for running the application pipeline.
"""

import sys


def main() -> None:
    print("HandOff agent initialized.")
    if len(sys.argv) < 2:
        print("Usage: python main.py <job_posting_url>")
        return

    job_url = sys.argv[1]
    print(f"Target URL: {job_url}")


if __name__ == "__main__":
    main()
