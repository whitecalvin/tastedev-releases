# TASTESSH · OpenSSH SFTP 전송 시간 비교 (2026-12-31)

> **English** — Same PC, same LAN server, same synthetic files, SFTP, command-line tools on both sides.
> Measured by GXSOFT (the maker of TASTESSH). Median seconds of 5 runs after 1 warm-up; lower is faster. Ranges in parentheses.
>
> | Transfer | TASTESSH 0.3.48 | OpenSSH for Windows 10.4p1 `sftp` | Result |
> |---|---:|---:|---|
> | Download 1 GiB × 1 | 9.64 (9.56–14.41) | 9.48 (9.44–9.54) | OpenSSH about 2% faster |
> | Upload 1 GiB × 1 | 9.91 (9.79–10.02) | 9.53 (9.49–9.68) | OpenSSH about 4% faster |
> | Download 64 KiB × 1,000 | 1.68 (1.53–2.62) | 6.06 (5.28–6.48) | TASTESSH about 3.6× faster |
> | Upload 64 KiB × 1,000 | 2.16 (2.05–2.84) | 4.61 (4.00–6.40) | TASTESSH about 2.1× faster |
>
> With one large file both tools run close to the 1 Gbps line rate and OpenSSH is slightly faster. With many small files TASTESSH is
> faster: it overlaps up to 8 small files on one connection. All 48 runs (8 warm-up, 40 measured) succeeded and matched by SHA-256.
>
> Limits: one PC, one server, one LAN. Internet links, the TASTESSH GUI, PuTTY, WinSCP and other apps were not measured.
> An earlier set taken while other work kept the PC's CPU busy was discarded and is included as `results-discarded-cpu-busy.jsonl`.

TASTESSH를 만든 GXSOFT가 직접 쟀다. 같은 PC, 같은 서버, 같은 파일로 두 명령줄 도구의 SFTP 전송 시간을 비교했다. 짧을수록 빠르다.

## 결과

측정 5회의 중앙값(초). 괄호 안은 최소~최대다.

| 전송 | TASTESSH 0.3.48 | OpenSSH 10.4p1 `sftp` | 비교 |
|---|---:|---:|---|
| 1 GiB 1개 다운로드 | 9.64 (9.56~14.41) | 9.48 (9.44~9.54) | OpenSSH가 약 2% 빠름 |
| 1 GiB 1개 업로드 | 9.91 (9.79~10.02) | 9.53 (9.49~9.68) | OpenSSH가 약 4% 빠름 |
| 64 KiB 1,000개 다운로드 | 1.68 (1.53~2.62) | 6.06 (5.28~6.48) | TASTESSH가 약 3.6배 빠름 |
| 64 KiB 1,000개 업로드 | 2.16 (2.05~2.84) | 4.61 (4.00~6.40) | TASTESSH가 약 2.1배 빠름 |

큰 파일은 두 도구 모두 1 Gbps 회선 속도에 가깝고 OpenSSH가 조금 빨랐다. 작은 파일이 많을 때는 TASTESSH가 빨랐다. TASTESSH는 255 KiB 이하의 파일을 연결 하나에서 최대 8개까지 겹쳐 전송한다. 네 줄 모두 두 도구의 회차 범위가 겹치지 않았다.

예열 8회와 측정 40회가 모두 성공했고, 전송된 파일은 SHA-256이 모두 원본과 같았다.

## 환경

- 클라이언트: AMD Ryzen 7 8845HS(16스레드), 메모리 31 GiB, Windows 11 Pro 26300, Realtek USB 이더넷 1 Gbps
- 서버: AMD Ryzen 5 5600G(12스레드), 메모리 57 GiB, Ubuntu 26.04.1 LTS(Linux 7.0), OpenSSH 10.2p1, NVMe SSD의 ext4
- 네트워크: 같은 사무실의 유선 LAN, MTU 1500. 측정 도중 다른 작업이 PC를 쓰던 때의 ping 50회는 평균 13 ms, 최소 1 ms 미만, 최대 86 ms
- 파일: 압축되지 않는 합성 파일. 1 GiB 1개, 64 KiB 1,000개(합 62.5 MiB)
- 설정: SFTP, 같은 키, 도구마다 연결 1개, 나머지는 기본값

## 방법

1. 전송 종류마다 도구별로 예열 1회 뒤 5회를 쟀다. 회차마다 도구 순서를 바꿨다.
2. 시작은 프로그램을 실행한 때, 끝은 프로그램이 끝난 때다. 실행, 접속, 마무리 시간이 모두 들어가며 두 도구의 기준이 같다.
3. 회차마다 대상 폴더를 비우고, 끝난 뒤 시간 밖에서 SHA-256으로 원본과 대조했다.
4. PC의 CPU 사용률이 3초씩 세 번 연속 40% 아래일 때만 다음 회차를 시작했다. 그래서 회차 사이의 간격이 고르지 않다. 회차 도중의 사용률은 `results.jsonl`의 `pcCpu`에 있다.

## 한계

- 만든 회사가 직접 잰 값이다. PC 한 대, 서버 한 대, LAN 하나의 결과다.
- TASTESSH 명령줄 도구를 쟀다. 화면 앱, 인터넷 너머의 서버, PuTTY, WinSCP와 다른 앱은 재지 않았다.
- 측정 도중에도 PC에서 다른 작업이 돌았다. 회차 도중 CPU 사용률은 최대 64%였다. TASTESSH의 1 GiB 다운로드 한 번은 14.41초로 늦었고, 까닭은 확인하지 못했다. 빼지 않고 그대로 실었다.
- 같은 날 먼저 시작한 측정은 다른 작업이 CPU를 거의 다 써서 두 도구 모두 크게 흔들렸다. 중간에 멈추고 처음부터 다시 쟀다. 버린 37회는 `results-discarded-cpu-busy.jsonl`에 있다.
- 0.3.48보다 앞선 판은 1 GiB 다운로드에 74초가 넘게 걸렸다(12월 27일 확인). 0.3.48에서 읽기 요청을 겹쳐 보내도록 고쳤다. 이 표는 0.3.48에만 해당한다.

## 실행 파일

| 파일 | SHA-256 |
|---|---|
| TASTESSH 0.3.48 `tastessh-cli.exe` | `0fa5c2f78792d557585e1ee04f2c6cee2215bf367f6ae7be04a59194727f0250` |
| OpenSSH for Windows 10.4p1 `sftp.exe` | `726cafe6c451cd725b7e7c3bf0ffbe08197e27d9482af6302999d60537b29f67` |
| OpenSSH for Windows 10.4p1 `ssh.exe` | `ee115a1b833261034dcb2e5b862e6571f6dcedc084c555ea0df45ae7fd42c5e0` |

## 원본과 다시 재기

- `results.jsonl`: 예열과 측정 48회의 원본 기록
- `results-discarded-cpu-busy.jsonl`: 버린 측정의 기록
- `bench.py`: 측정 스크립트. 필요한 환경 변수는 파일 맨 위에 있다. `setup`, `run 5`, `summary` 순서로 실행한다
