# S31 warm reboot regression

Install pyserial on the host and connect the board's UART console. The image
must allow root login without a password. Leave USB storage and Ethernet
attached to exercise the usual CoreBoard boot path.

Run ten software reboots without touching the board's reset button:

```sh
python3 tests/hardware/warm_reboot.py --port /dev/ttyUSB0 \
    --cycles 10 --timeout 60 --log-dir warm-reboot-logs
```

On Windows, use the COM port name, for example `--port COM7`.
Each cycle must print a new Linux boot banner, reach the login prompt and
execute a command in a root shell. A panic, LP boot failure or timeout returns
a nonzero exit status. Serial logs are retained for every cycle, including
the failed cycle. A hardware reset must start a new test run.
