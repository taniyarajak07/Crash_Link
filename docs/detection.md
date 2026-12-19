# CrashLink detection — DEMO ONLY

These thresholds are engineering guesses. They have **not been tuned or validated against real crash data**. Use synthetic tests. The detector never contacts emergency services.

## Decision rules

| Signal | Default | Reason |
| --- | --- | --- |
| Raw acceleration | ≥4 g, requested every 20 ms | Vector magnitude includes gravity. A spike opens a candidate without confirming it. |
| GPS speed | >20 km/h before impact, ≤5 km/h at or after impact | Require prior travel and allow some speed noise near zero. |
| Timing | ≤4 s between speed fixes, 4 s candidate timeout | Reject unrelated stops. Repeated impacts update the peak without extending the timeout. |
| GPS quality | Fix age ≤2 s on arrival, strictly increasing timestamps | Ignore stale, future or duplicated fixes and negative or nonfinite speeds. A pre-impact stop clears prior motion. |
| Optional gyro | ≥4 rad/s within 1 s either side of impact, observed before confirmation | Flag possible rollover. Rotation alone cannot confirm a crash. |
| Countdown | 12 s, configurable from 10 to 15 s | Give the user time to cancel after the GPS confirmation. |
| Secondary-collision guard | 60 s after alert or cancellation | Suppress repeated handling signals and clear accumulated evidence before rearming. |

## State machine

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> MONITORING: start
    MONITORING --> SUSPECTED_IMPACT: acceleration spike
    SUSPECTED_IMPACT --> IGNORED_DROP: no qualifying stop by timeout
    IGNORED_DROP --> MONITORING: 1 s
    SUSPECTED_IMPACT --> COUNTDOWN: qualifying speed drop
    COUNTDOWN --> CANCELLED: cancel button or notification tap
    COUNTDOWN --> ALERT_SENT: countdown expires
    CANCELLED --> MONITORING: cooldown expires
    ALERT_SENT --> MONITORING: cooldown expires
```

`IGNORED_DROP` means insufficient evidence. It does not prove a phone drop. `ALERT_SENT` means the local demo callback fired. It provides no network delivery guarantee.

## Integration hooks

Keep one detector alive across screens. After user opt-in, use the following in an async controller method.

```dart
final detector = CrashDetector(
  onAlert: (e) => debugPrint(e.label),
  onCancel: () => debugPrint('Demo cancelled'),
  onError: (error) => debugPrint('Detection issue: $error'),
);
await detector.start(demo: true);
detector.injectDemo(DemoScenario.realCrash);
```

Import `package:crashlink/services/crash_detector.dart`. Other scenarios are `normalDriving`, `phoneDrop` and `hardBraking`. Demo mode subscribes to no hardware streams. For live foreground readings, use `await detector.start()` on a fresh instance and omit injection.

Listen with `ListenableBuilder` or `addListener`. During `CrashState.countdown`, display the time left until `cancelUntil` with a UI ticker and bind an “I'm OK” button to `detector.cancel`. Call `detector.dispose()` when the owner is destroyed. The existing home screen is unchanged and does not start this service.

If GPS is disabled, denied or permanently denied, handle `LocationProblem` in `onError`. Offer device or app settings on request. A required stream failure disarms monitoring. A confirmed countdown continues and returns to idle after cooldown. Gyroscope failures leave both required gates active.

## Native setup and limits

- Android needs foreground location permissions, notification permission, vibration support and a valid launcher icon. Use compile SDK 34 or higher and enable core library desugaring for [notifications 17.x](https://pub.dev/packages/flutter_local_notifications/versions/17.2.4). Include the [TTS service query](https://pub.dev/packages/flutter_tts/versions/4.2.5) on Android 11+.
- On iOS provide [location usage text](https://pub.dev/packages/geolocator/versions/12.0.0), configure the notification center delegate and request sound permission. Coordinate the notification handler with any existing app-wide handler.
- The OS controls alarm volume, vibration and speech. Verify these on hardware. The timers and guard are in memory. App suspension, disposal or process death can interrupt them.
- Slow impacts, GPS loss and a second genuine collision during cooldown can be missed. A dropped phone followed by sudden braking can still trigger a false alert. No background service or backend delivery is included.
