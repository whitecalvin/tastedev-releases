# SFTP 전송 속도 비교 측정 (2026-12-27)

> **English** — Same PC, same LAN server, same synthetic files, SFTP only, 2 concurrent transfers.
> Measured by GXSOFT (the maker of TASTEFTP). Median seconds of 5 runs after 1 warm-up per app; lower is faster.
>
> | Transfer | TASTEFTP 0.3.37 | FileZilla 3.72.1 | WinSCP 6.7.2 | Cyberduck CLI 9.7.0 |
> |---|---:|---:|---:|---:|
> | Download 1 GiB × 1 | 10.97 | 9.38 | 11.14 (no clear difference) | 28.99 |
> | Upload 1 GiB × 1 | 10.77 | 9.78 | 9.99 | 54.96 |
> | Download 64 KiB × 1,000 | 1.96 | 6.26 | 3.11 | 13.77 |
> | Upload 64 KiB × 1,000 | 1.80 | 4.69 | 2.03 | 13.27 (4 runs) |
>
> TASTEFTP was fastest with many small files; FileZilla was faster with one 1 GiB file, and WinSCP was faster at uploading it.
> 79 of 80 measured runs succeeded: one Cyberduck small-file upload hit the 600 s limit. In a separate check on a busier PC,
> the TASTEFTP and WinSCP small-file download ranges overlapped. "2 concurrent transfers" means 2 connections; TASTEFTP
> overlaps up to 8 small files per connection, and WinSCP ran as two processes for small files.
>
> Limits: one PC, one server, one LAN; FTP/FTPS and internet links not measured; TASTEFTP, WinSCP and Cyberduck were driven
> through their command lines, FileZilla through its GUI queue. Ranges and details below (Korean).

TASTEFTP를 만든 GXSOFT가 직접 쟀다. 같은 PC, 같은 서버, 같은 파일로 네 제품의 SFTP 전송 시간을 비교했다. 짧을수록 빠르다.

## 결과

측정 5회의 중앙값(초). 괄호 안은 최소~최대다.

| 전송 | TASTEFTP 0.3.37 | FileZilla 3.72.1 | WinSCP 6.7.2 | Cyberduck CLI 9.7.0 |
|---|---:|---:|---:|---:|
| 1 GiB 1개 다운로드 | 10.97 (10.36~24.45) | 9.38 (9.34~9.74) | 11.14 (9.57~14.03) | 28.99 (25.44~90.14) |
| 1 GiB 1개 업로드 | 10.77 (10.57~37.03) | 9.78 (9.52~10.52) | 9.99 (9.67~10.12) | 54.96 (50.69~57.15) |
| 64 KiB 1,000개 다운로드 | 1.96 (1.86~2.16) | 6.26 (5.89~6.60) | 3.11 (3.08~3.16) | 13.77 (12.94~14.67) |
| 64 KiB 1,000개 업로드 | 1.80 (1.75~1.85) | 4.69 (4.60~5.21) | 2.03 (1.98~2.03) | 13.27 (13.21~13.36, 4회) |

두 제품의 회차 범위가 겹치면 우열을 말하지 않는다. 이 기준으로 TASTEFTP와 비교하면 다음과 같다.

| 전송 | FileZilla | WinSCP | Cyberduck CLI |
|---|---|---|---|
| 1 GiB 1개 다운로드 | FileZilla가 약 1.2배 빠름 | 차이 없음 | TASTEFTP가 약 2.6배 빠름 |
| 1 GiB 1개 업로드 | FileZilla가 약 1.1배 빠름 | WinSCP가 약 1.1배 빠름 | TASTEFTP가 약 5.1배 빠름 |
| 64 KiB 1,000개 다운로드 | TASTEFTP가 약 3.2배 빠름 | TASTEFTP가 약 1.6배 빠름 | TASTEFTP가 약 7.0배 빠름 |
| 64 KiB 1,000개 업로드 | TASTEFTP가 약 2.6배 빠름 | TASTEFTP가 약 1.1배 빠름 | TASTEFTP가 약 7.4배 빠름 |

측정 80회 중 79회와 예열 16회가 성공했다. Cyberduck의 작은 파일 업로드 1회는 600초 안에 끝나지 않아 실패로 기록하고 중앙값에서 뺐다. 성공한 회차의 파일은 SHA-256이 모두 원본과 같았다.

## 환경

- 클라이언트: AMD Ryzen 7 8845HS(16스레드), Windows 11 Pro 26300, Realtek USB 이더넷 1 Gbps
- 서버: AMD Ryzen 5 5600G(12스레드), Ubuntu, OpenSSH 10.2p1, 1 Gbps, 저장소는 ext4 이미지
- 네트워크: 같은 사무실의 유선 LAN. 측정 직전 ping 50회는 모두 1 ms 미만, 손실 0%
- 파일: 압축되지 않는 합성 파일. 1 GiB 1개, 64 KiB 1,000개(합 62.5 MiB)
- 설정: SFTP, 같은 ed25519 키, 동시 전송 2, 속도 제한 없음

## 방법

1. 전송 종류마다 제품별로 예열 1회 뒤 5회를 쟀다. 회차마다 제품 순서를 한 칸씩 돌렸다.
2. 시작은 전송 명령을 보낸 때다. TASTEFTP, WinSCP, Cyberduck은 명령줄로 재서 실행과 접속 시간이 들어간다. FileZilla는 이미 떠 있는 창의 대기열을 시작하므로 앱을 켜는 시간이 빠진다.
3. 끝은 모든 대상 파일이 제 크기가 된 때다. 다운로드는 PC에서 20 ms, 업로드는 서버에서 50 ms 간격으로 확인했다.
4. WinSCP 명령줄은 세션 하나로 전송한다. 동시 전송 수를 맞추려고 작은 파일 묶음은 반씩 나눠 두 개를 함께 실행했다. 1 GiB 파일은 하나로 실행했다.
5. TASTEFTP의 명령줄은 화면판과 같은 전송 엔진을 쓴다. 화면판 자체는 재지 않았다.
6. 동시 전송 2는 연결 2개를 뜻한다. TASTEFTP는 작은 파일을 연결 하나에서 최대 8개까지 겹쳐 처리한다. WinSCP는 작은 파일에서 프로그램을 두 개 실행한 값이다.

## 한계

- 만든 회사가 직접 잰 값이다. PC 한 대, 서버 한 대, LAN 하나의 결과다.
- 측정 중 PC와 서버에서 다른 작업이 돌고 있었다. PC 전체 사용률은 `results.jsonl`의 `pcBusyPercent`에 있다. TASTEFTP의 1 GiB 다운로드 24.5초는 사용률 92%, 업로드 37.0초는 37%일 때의 값이다. 업로드가 늦은 까닭은 확인하지 못했다. 빼지 않고 그대로 실었다.
- TASTEFTP 명령줄은 다운로드가 끝난 뒤 받은 파일을 처음부터 다시 읽어 해시를 확인한다. 작은 파일 1,000개에서 이 확인에 약 6초가 더 걸리며 표에는 넣지 않았다. `exitSeconds`에 있다. 새로 쓴 파일을 처음 읽을 때 드는 시간으로, 단순 복사본에서도 첫 읽기는 7.5초, 두 번째 읽기는 0.35초였다.
- 끝을 재는 기준이 결과를 바꾸는지 보려고 작은 파일 다운로드를 WinSCP와 번갈아 5회 더 쟀다(`results-endcheck.jsonl`). 밖에서 잰 값과 TASTEFTP 전송 엔진이 저장 완료를 알린 값(`engineSeconds`)은 0.2초 안에서 같았다. 이때는 PC가 더 바빠(사용률 31~92%) TASTEFTP 2.09~4.37초, WinSCP 3.28~4.01초로 범위가 겹쳤다.
- FTP, FTPS, 인터넷 너머의 서버, Cyberduck 화면판, WinSCP 화면판은 재지 않았다.
- 2026-10-30 측정(TASTEFTP 0.2.50, FileZilla 3.71.1)과는 제품 판과 측정 당시 부하가 달라 두 수치를 직접 비교하지 않는다.

## 실행 파일

| 제품 | SHA-256 |
|---|---|
| TASTEFTP 0.3.37 Windows x64 zip 안의 `tasteftp.exe` | `1271a8b8ce41ccf44f793046a726f5f310c2b349fb19b3d3a14c7a6c93c28e48` |
| FileZilla 3.72.1 | `bb5bc155da329683a1948efdbb486dead294ffa2bda87ed82ae36e03f978d436` |
| WinSCP 6.7.2 휴대용 zip | `003abeb70e01674b3b817e0df748f5d431950cdc05c69f93908fa6ad5a716fd9` |
| Cyberduck CLI 9.7.0 msi | `7a279cf7fe03b3458a2f761ada7e89e69593bc8ba1bf2d83622ea14f4ab4ad74` |

## 원본과 다시 재기

- `results.jsonl`: 예열과 측정 96회의 원본 기록
- `results-endcheck.jsonl`: 끝을 재는 기준을 확인한 12회의 기록
- `results-0.3.34.jsonl`: 작은 파일 전송을 개선하기 전 판의 같은 측정 96회
- `bench.py`: 한 회차를 재는 스크립트. 필요한 환경 변수는 파일 맨 위에 있다
- `run-all.sh`: 전체 순서. 환경 변수를 적은 `env.sh`는 직접 만들어야 한다
- `summarize.py`: 중앙값과 범위 집계
