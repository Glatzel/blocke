# UI Architecture & State Diagrams

English engineering diagrams describing screen navigation, periodic sensor/weather refresh, automatic fallback to Wi-Fi Setup when no Wi-Fi connection is available, QR provisioning (performed by younger family members), and conditional Home screen rendering logic for `GDEY027T91` (`264×176` B&W e-ink).

## 1. UI Navigation & Operational State Machine

```mermaid
stateDiagram-v2
    [*] --> Boot

    state Boot {
        [*] --> InitHardware
        InitHardware --> CheckWiFi: "SHT40 + SSD1680 OK"
    }

    CheckWiFi --> HomeScreen: "Saved WiFi connected"
    CheckWiFi --> WiFiProvision: "No credentials / WiFi unreachable"

    state "Display Cycle (Elderly-Friendly)" as DisplayCycle {
        HomeScreen --> CalendarScreen: "Next press / CW turn"
        CalendarScreen --> ForecastScreen: "Next press / CW turn"
        ForecastScreen --> WiFiProvision: "Next press / CW turn"
        WiFiProvision --> HomeScreen: "Next press / CW turn"

        CalendarScreen --> HomeScreen: "60 s idle timeout"
        ForecastScreen --> HomeScreen: "60 s idle timeout"
    }

    state HomeScreen {
        [*] --> HomeClear
        HomeClear --> HomeRainAlert: "Precip forecast <= 6 h"
        HomeRainAlert --> HomeClear: "No precip <= 6 h"
    }

    state WiFiProvision {
        [*] --> SoftAPWaiting: "Start AP + QR (V3-M)"
        SoftAPWaiting --> ConnectingSTA: "Portal submits SSID/pass"
        ConnectingSTA --> SyncingTimeWeather: "STA connected"
        ConnectingSTA --> SoftAPWaiting: "Auth failed / retry"
        SyncingTimeWeather --> [*]: "NTP + weather saved"
    }

    SyncingTimeWeather --> HomeScreen: "Auto return"
    DisplayCycle --> DeepSleep: "Idle & no active AP"
    DeepSleep --> PeriodicWake: "RTC timer (e.g. 5-30 min)"
    DeepSleep --> DisplayCycle: "Button / encoder wake"
    PeriodicWake --> WiFiProvision: "WiFi sync failed after retries"
    PeriodicWake --> DeepSleep: "Refresh complete"
```

## 2. Periodic Wake, Sensor Read, Weather Sync & E-Ink Refresh

```mermaid
sequenceDiagram
    autonumber
    participant RTC as RTC Timer / Button
    participant MCU as ESP32-C3 SuperMini
    participant SHT as SHT40 (I2C)
    participant NET as NTP + Weather API
    participant EPD as GDEY027T91 (SSD1680)

    RTC->>MCU: Wake from deep sleep
    MCU->>SHT: Trigger high-precision measurement
    SHT-->>MCU: Temp (deg C) & RH (%)

    alt Weather cache expired or manual sync
        MCU->>NET: Enable Wi-Fi STA & connect
        alt Wi-Fi connected
            NET-->>MCU: Local time (NTP) + today + 4-day forecast + precip window
            MCU->>MCU: Update RTC, lunar date & solar term cache
            MCU->>MCU: Disable Wi-Fi radio to save power
        else Wi-Fi unavailable after retries
            MCU->>EPD: Jump directly to Screen 4 (Wi-Fi QR Setup)
            Note over MCU,EPD: No Wi-Fi icon is needed on Home
        end
    else Use cached weather
        MCU->>MCU: Read forecast cache from RTC RAM / NVS
    end

    MCU->>EPD: Render active screen buffer (264x176, 1-bit)
    alt Partial refresh count < N and layout unchanged
        EPD-->>MCU: Fast partial refresh (~0.3 s)
    else Periodic anti-ghosting or page change
        EPD-->>MCU: Full refresh (~2-3 s)
    end
    MCU->>EPD: Enter display deep sleep (0 uA retention)
    MCU->>RTC: Arm next wake timer & enter deep sleep
```

## 3. QR Wi-Fi Provisioning Flow (Younger Family Member Setup)

```mermaid
sequenceDiagram
    autonumber
    participant Phone as Family Member Phone
    participant MCU as ESP32-C3 SuperMini
    participant EPD as GDEY027T91 (SSD1680)
    participant NVS as Flash (NVS)
    participant API as NTP + Weather API

    Note over MCU,EPD: Auto-entered when Wi-Fi is missing, or manually via Screen 4
    MCU->>MCU: Start SoftAP (SSID: warm-home AP, IP: 192.168.4.1)
    MCU->>EPD: Show QR (V3-M), live T/RH strip & steps 1-2-3
    Phone->>EPD: Scan QR code with camera
    Phone->>MCU: Join SoftAP automatically
    Phone->>MCU: Open captive portal http://192.168.4.1
    Phone->>MCU: Submit home Wi-Fi SSID, password & city
    MCU->>EPD: Update status pill -> Connecting
    MCU->>API: Connect home Wi-Fi STA
    alt Connection succeeds
        MCU->>NVS: Save credentials & city
        API-->>MCU: Return NTP time & 4-day forecast
        MCU->>MCU: Stop SoftAP
        MCU->>EPD: Auto-return to Home Screen (full refresh)
    else Connection fails
        MCU->>EPD: Update status pill -> Retry / Waiting
        Phone->>MCU: Re-enter credentials via portal
    end
```

## 4. Home Screen Rendering Decision Logic

```mermaid
flowchart TD
    A["Render Home Screen (264x176, 1-bit)"] --> B{"Wi-Fi Configured & Reachable?"}
    B -- "No" --> B1["Jump Directly to Screen 4: Wi-Fi QR Setup"]
    B -- "Yes" --> C["Top Bar: Date (bold), Weekday Pill, Lunar & Battery"]
    C --> D["Left Panel: Solid Unbroken Temp (56 px) & Humidity (42 px)"]
    C --> E["Right Panel: Today Icon, Condition (bold) & Temp Range"]
    E --> F{"Precipitation within next 6 h?"}
    F -- "Yes" --> F1["Solid Black Pill (white text): Rain in 1 h"]
    F -- "No" --> F2["Outline Pill (black text): No Rain Soon"]

    D --> G["Draw Page Dots (1/4) under Right Panel"]
    F1 --> G
    F2 --> G
    G --> H{"Full Refresh Needed?"}
    H -- "Yes (page change / every N wakes)" --> H1["SSD1680 Full Refresh"]
    H -- "No (same page, minor digit delta)" --> H2["SSD1680 Fast Partial Refresh"]
```
