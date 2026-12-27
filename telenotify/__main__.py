"""Preview both messages without configuring a bot."""

import argparse

from .jobs import notify_job


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", required=True, metavar="NAME", help="Public job label")
    args = parser.parse_args()
    try:
        with notify_job(args.preview):
            pass
        with notify_job(args.preview):
            raise RuntimeError("local example")
    except RuntimeError:
        pass
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
