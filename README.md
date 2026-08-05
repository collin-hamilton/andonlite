# andonlite

andonlite is a small retrofit production monitor for a station that needs counts, assistance calls and a clear response history without replacing the controller. it records production events locally, calculates basic OEE and keeps each andon call open until it is acknowledged and resolved.

the browser dashboard runs without hardware. an esp32 sketch is included for a physical call button, part-count input and stack-light outputs.

## features

- records run, stop, good-part and reject events in sqlite.
- calculates availability, performance, quality and OEE from one ideal cycle time.
- creates categorized andon calls with open, acknowledged and resolved states.
- measures acknowledgement response time.
- rejects duplicate starts, invalid stops and repeated resolution.
- provides a local operator dashboard with no account or cloud service.
- includes esp32 MQTT firmware with debounced edge events.

## quick start

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
andonlite --demo
```

open `http://127.0.0.1:8044`. use a new database name when you want a clean station history.

## metric assumptions

- availability is recorded run time divided by elapsed scheduled time after the first start.
- performance is ideal cycle time multiplied by total count, divided by recorded run time, capped at 100%.
- quality is good count divided by total count.
- OEE is the product of those three values.

planned breaks and schedule calendars are intentionally not guessed. a production deployment should provide them explicitly.

## running tests

```sh
python -m unittest discover -s tests -v
```

the tests verify exact OEE components, call response time and invalid state transitions.

## important limitation

andonlite is an operational visibility tool, not an emergency-stop, alarm or safety system. button presses and MQTT messages must never replace rated safety hardware or the machine's approved fault handling.

