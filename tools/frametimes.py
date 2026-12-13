#!/usr/bin/env python3
"""Find stutters in a PresentMon capture of th11.exe and, given the client's /perf trace, what the client was doing.
Usage: tools/frametimes.py frames.csv [th11_perf_<time>.csv]
Capture: PresentMon --process_name th11.exe --output_file frames.csv --timed 180 --terminate_after_timed --qpc_time
A stutter is a frame that took over 1.5x the median frame (about 25 ms at 60 fps). Matching it to client work needs
--qpc_time, which puts PresentMon on the clock the trace uses."""
import csv
import statistics
import sys

SPIKE_FACTOR = 1.5
WORST = 10
# Frame start columns PresentMon may write, and their unit in ms ("qpc": counter ticks, needs the trace's frequency).
TIME_COLUMNS = {"CPUStartQPC": "qpc", "CPUStartQPCTime": 1.0, "CPUStartTime": 1.0, "TimeInSeconds": 1000.0}
INTERVAL_COLUMNS = ["MsBetweenPresents", "msBetweenPresents"]


def read_frames(lines):
	"""PresentMon CSV lines -> (time unit, [(frame start, ms since the previous frame)]) for th11.exe's frames."""
	rows = csv.DictReader(lines)
	header = rows.fieldnames or []
	time_column = next((name for name in TIME_COLUMNS if name in header), None)
	interval_column = next((name for name in INTERVAL_COLUMNS if name in header), None)
	if not time_column or not interval_column:
		raise ValueError(f"unknown PresentMon columns: {', '.join(header)}")
	frames = []
	for row in rows:
		if row.get("Application", "th11.exe").lower() != "th11.exe":
			continue
		try:
			frames.append((float(row[time_column]), float(row[interval_column])))
		except ValueError:  # "NA" on the first frame
			continue
	return TIME_COLUMNS[time_column], frames


def read_trace(lines):
	"""/perf CSV lines -> (QPC ticks per second, [(start, end, name)])."""
	lines = list(lines)
	frequency = int(lines[0].split("=", 1)[1])
	return frequency, [(int(start), int(end), name) for start, end, name in csv.reader(lines[2:]) if start]


def spikes(frames):
	"""-> (median frame ms, [(frame start, ms)] over SPIKE_FACTOR x the median)."""
	median = statistics.median(ms for _, ms in frames)
	return median, [(start, ms) for start, ms in frames if ms > median * SPIKE_FACTOR]


def overlapping(start_ms, length_ms, events):
	"""Client events [(start ms, end ms, name)] that ran during the frame ending at start_ms (it began length_ms earlier)."""
	return [event for event in events if event[0] <= start_ms and event[1] >= start_ms - length_ms]


def report(frame_lines, trace_lines=None):
	"""-> the report's lines."""
	unit, frames = read_frames(frame_lines)
	if len(frames) < 2:
		return ["No th11.exe frames in the capture."]
	events = None
	if trace_lines is not None:
		frequency, trace = read_trace(trace_lines)
		if unit != "qpc":
			return ["The trace needs a --qpc_time capture to line up with it."]
		unit = 1000.0 / frequency
		events = [(start * unit, end * unit, name) for start, end, name in trace]
	elif unit == "qpc":
		unit = None  # ticks without a frequency: frame times only
	median, found = spikes(frames)
	minutes = sum(ms for _, ms in frames) / 60000
	lines = [f"{len(frames)} frames over {minutes:.1f} min, median {median:.2f} ms; "
		f"{len(found)} stutter(s) over {median * SPIKE_FACTOR:.1f} ms ({len(found) / minutes:.1f}/min)"]
	if events is not None:
		suspends = [event for event in events if event[2] == "suspend"]
		lines.append(f"Client: {sum(1 for e in events if e[2] == 'poll')} polls, "
			f"{sum(1 for e in events if e[2] == 'write')} writes, {len(suspends)} game freezes"
			+ (f" (longest {max(e[1] - e[0] for e in suspends):.2f} ms)" if suspends else ""))
	explained = 0
	for start, ms in sorted(found, key=lambda frame: -frame[1])[:WORST] if unit else []:
		when = start * unit
		line = f"  {ms:7.1f} ms frame at {(when - frames[0][0] * unit) / 1000:8.2f} s"
		if events is not None:
			during = overlapping(when, ms, events)
			names = sorted({name for _, _, name in during})
			explained += bool({"suspend", "write"} & set(names))
			line += f": {', '.join(names) or 'no client work'}"
		lines.append(line)
	if events is not None and found:
		lines.append(f"{explained} of the {min(len(found), WORST)} worst overlap a client write or freeze")
	return lines


def main(argv):
	if len(argv) not in (2, 3):
		print(__doc__)
		return 2
	with open(argv[1], newline="") as frames:
		trace = open(argv[2], newline="") if len(argv) == 3 else None
		try:
			print("\n".join(report(frames, trace)))
		except ValueError as e:
			print(f"{argv[1]}: {e}")
			return 1
		finally:
			if trace:
				trace.close()
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv))
