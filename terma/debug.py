"""heheheh"""

import argparse
from terma.main import main

parser = argparse.ArgumentParser()
parser.add_argument(
    "-r", "--return", help="enable return to previous node funtionality "
)
parser.add_argument(
    "-d",
    "--dev",
    help="run in dev therefore constant reloading of config files and story files ",
)
parser.add_argument("-c", "--chapter", help="Chapter to start from")
parser.add_argument("-p", "--place", help="Chapter to start from")
parser.add_argument("-e", "--event", help="load event from a file")
parser.add_argument("-m", "--mute", help="mute sound", action='store_true')
parser.add_argument("-tank", "--tank", help="create player as a tank", action='store_true')
parser.add_argument("-sub", "--subchapter", help="a sub chapter to start from")
parser.add_argument("-s", "--story", help="path to the story")
parser.add_argument('--menu', dest='menu', action='store_true', help="show menu")
parser.add_argument('--no-menu', dest='menu', action='store_false', help="hide menu")
parser.set_defaults(menu=True)  # or False if you prefer hidden by default
args = parser.parse_args()
kwargs = {"menu": args.menu}
if args.chapter:
    kwargs["chapter_id"] = int(args.chapter)
if args.tank:
    kwargs["tank"] = args.tank
if args.mute:
    kwargs["mute"] = args.mute
if args.story:
    kwargs["story"] = args.story
if args.subchapter:
    kwargs["subchapter"] = args.subchapter
if args.event:
    kwargs["event"] = args.event
main(**kwargs)
