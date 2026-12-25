# Cold and prewarmed browser starts

Measured locally on 2026-12-25 with Chrome 159.0.8154.113 on Apple M5. Headless, one browser at a time, on battery power. This is not a measurement of any cloud service.

| Step | Condition | Median | 5th to 95th percentile | Slowest |
|---|---|---|---|---|
| Request to page ready | cold | 0.311 s | 0.252 to 0.441 s | 0.500 s |
| Request to page ready | prewarmed | 0.041 s | 0.038 to 0.044 s | 0.044 s |
| Start and connect to the process | cold | 0.288 s | 0.228 to 0.418 s | 0.477 s |
| Start and connect to the process | prewarmed | 0.274 s | 0.224 to 0.362 s | 0.477 s |
| Load the test page | cold | 0.022 s | 0.021 to 0.024 s | 0.041 s |
| Load the test page | prewarmed | 0.041 s | 0.038 to 0.044 s | 0.044 s |
| Stop all of its processes | cold | 0.169 s | 0.154 to 0.177 s | 0.181 s |
| Stop all of its processes | prewarmed | 0.178 s | 0.171 to 0.206 s | 1.210 s |

| Condition | Sessions | Ready within 1 s |
|---|---|---|
| cold | 40 | 40 |
| prewarmed | 40 | 40 |

A prewarmed browser also has to start, but before the request arrives. Every browser had its own process and empty profile, served one request and was then destroyed.
