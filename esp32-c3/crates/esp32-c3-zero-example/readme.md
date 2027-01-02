# esp32-c3-zero-example

Standalone hardware example binaries for the Waveshare ESP32-C3-Zero.

## Binaries

| Binary | Description |
| :--- | :--- |
| `alloc-string` | Heap allocation test with `esp-alloc` |
| `blinky` | Onboard WS2812 blink demo using `driver-ws2812` |
| `blinky_led5050` | GPIO RGB LED5050 blink demo |
| `hello_world` | Minimal `esp-println` startup demo |
| `lcd1602` | 16x2 PCF8574 I2C character LCD demo using `driver-i2c-char-lcd` |
| `manual_wakeup_light` | Light sleep with GPIO wakeup demo |
| `pwm_led5050` | PWM LED5050 brightness control |
| `rainbow` | Rainbow color cycle on WS2812 LED using `driver-ws2812` |
| `rng` | Hardware RNG output demo |
| `sht40` | Periodic SHT40 temperature & humidity readout via `driver-sht4x` |

## Running

```bash
cargo run --bin lcd1602
```

## References

- <https://www.waveshare.com/wiki/ESP32-C3-Zero>
