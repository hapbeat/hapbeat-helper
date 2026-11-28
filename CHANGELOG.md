# Changelog

このファイルの形式は [Keep a Changelog](https://keepachangelog.com/ja/1.1.0/) に、
バージョニングは [Semantic Versioning](https://semver.org/lang/ja/) に従う。

## [Unreleased]

hapbeat-contracts の `specs/cue-table.md`（ブランチ `feat/scene-pan-rate`、DEC-113。未リリース）と
`specs/scene-recording.md`（ブランチ `feat/scene-game-edits`、DEC-114。未リリース）に従う。

### Added

- `scene build`・`scene session`・`scene check`: `viewer-lib.json`（`session.json` の `lib`）の
  `kind`（`game` が既定、`video`）を検証し、`scene build` はそのまま写す（無ければ書かない）。
  `kind` が `game` のプロジェクトの `Saved/HapticViewer/viewer-edits.json` に発生ごとの上書きがあれば、
  使われないことを警告する（誤りにはしない。ファイルは消さない）。ゲームのプロジェクトで Scene で
  直した強さは cue 表の倍率に入る。

- `cues validate`・`scene check`: cue 表の触覚の route の左右比 `pan`（−1..1）と再生速度 `rate`
  （0.25..4）、ループの cue の route の `panMap`・`rateMap`（`levelMap` と同じ形で、範囲はそれぞれ
  −1..1・0.25..4）を検証する。Map はループの cue だけ、固定の値と Map を一緒に書くのは誤り。
  イベントの一覧（inventory）の `events[]` の `pan`・`rate`・`panMap`・`rateMap` も同じ規則で検証する。
- `cues scan`（Unity）: Event Map の項目の StreamPan・StreamRate の binding を `panMap`・`rateMap`
  として一覧に書く（StreamRate は Unity SDK の binding の出力の 3 つ目）。cue 表のループの入力は 1 つ
  なので、StreamGain の binding と同じ入力（読む Transform・プロパティ・入力の範囲）を読むときか、
  その項目の binding がそれ 1 つのときだけ書き、ほかは警告して書かない。今まで StreamPan の binding は
  「cue 表に入らない」と警告して落としていた。
- `cues init`: 一覧の `pan`・`rate`（既定の 0・1 は書かない）とループの `panMap`・`rateMap` を
  route に写す。まとめる条件（cue-table §10.3）にこの 4 つを足し、書かなかった Map を「人が決める
  こと」に出す。

## [1.0.0] - 2026-11-06

全製品を 1.0.0 にそろえる版（DEC-096）。通信の規則は hapbeat-contracts `v1.0.0`
（`specs/stream-session.md`・`specs/helper-streaming.md`・`specs/helper-ws.md`・
`specs/message-format.md` §0xFF・`specs/serial-config.md` §4.1 / §4.23）に従う。

### Changed

- PONG の stream tail を 1.x の規則で分類する。volume_wiper の後に 1 byte も無いものだけを
  Stream Gen 1 とし、`HBS2` で始まり extension_version 1 の 32 byte 以上の tail を Stream Gen 2
  とする（33 byte 目以降・reserved・未知の flag は無視）。それ以外は無視して分類を変えない。
- 探索の broadcast と生存確認の unicast の PING を 8 byte にした。lease を取る 16 byte の
  拡張 PING は、stream 中の機体と、stream を終えてから 15 秒以内の機体へ unicast でだけ送る。
- client incarnation を機体ごとに持つ。他のアプリに奪われた（superseded）機体は、
  `lease_reissued` 付きの応答か、`stream_begin` の `takeover: true` があるまで保留する。
  `takeover` の無い `stream_begin` では取り返さず、`stream_ack` の `deferred` に入れる。
- stream を終えて 15 秒を過ぎた機体への `stream_begin` は、先に拡張 PING で lease を取り直してから
  BEGIN を送る。機体の lease は切れているので、古い ticket の BEGIN は `STREAM_LEASE_INVALID` で
  拒否され、回復の間に短いクリップが終わって鳴らなかった。
- Stream Gen 2 の BEGIN を、最初の 3 回の DATA の前と、以後 500 ms ごとに再送する。
  client の DATA が 3 秒以上途切れたら、新しい世代で始め直す。

### Added

- `stream_lost`（`{"stream_id", "targets", "reason"}`）。機体の再起動・lease の変化・
  奪取・STOP_ALL・target の不一致・応答なしで stream が終わったときに送る。古い識別のまま
  DATA を送り続けない。
- 機体の ERROR（0xFF）を受ける。lease 切れ・timeout・BEGIN 未着・世代の不一致は helper が
  自分で回復し、回復できなければ `stream_lost`（`unreachable`）を送る。`health:` 行に
  `device_errors` と `stream_lost` の数を加えた。
- `helper_hello` に `generation`・`types`（扱う request の type の一覧）・`features` を加えた。
- `get_info_result` に機体の `caps`・`stream_formats`・`stream_protocol`・
  `storage_incompatible` をそのまま載せる。
- `reset_storage`（`{"ip", "area"}`）を機体の TCP コマンドへ中継する。
- Kit を書き込む前に、manifest の `schema_version` と `install-clips` の形式を機体の
  `caps.kit_schema`・`caps.kit_clip_formats` と照合し、合わなければ書き込まない。

- `scene build`: ゲームの録画（`session.json` と PNG 連番か動画）から
  `<プロジェクト>/Saved/HapticViewer/` に `full_replay.mp4`・`viewer-data.json`・
  `viewer-lib.json` を書く（hapbeat-contracts `specs/scene-recording.md`）。
  同じフォルダの `studio-scene-ui.json` などは残す。ffmpeg（libx264）が必要。
- `cues validate`: cue 表を schema と `specs/cue-table.md` §6 の規則で検証する
  （標準ライブラリのみ）。WAV の有無は viewer-lib の `paths` が分かる時だけ確かめる。
- AI エージェントがゲームの触覚イベントから cue 表の初版を作り、全 cue を起こす録画を
  確かめるための命令（DEC-101、hapbeat-contracts `specs/cue-table.md` §10・
  `specs/scene-recording.md` §5〜§7）:
  - `cues scan --unity`: Unity の Event Map と、それを鳴らすシーン・prefab・Animator の
    trigger を読み、イベントの一覧（`inventory.json`）と配線の一覧（`wiring.md`）を書く。
  - `cues init`: 一覧（または `--add` の名前、`--from-session` の記録）から cue 表の初版を作るか、
    既存の表に足りない cue だけを足す（`--into`）。WAV を写し、`hapbeat-scene.json` の
    `bindings` を書く。決められない項目（宛先が全員・部位でない、WAV が無い）は未定のまま報告する。
  - `scene session`: 記録のログ（JSON Lines、エンジンのログの `HAPBEAT_SCENE ` 行も可）と
    プロジェクトの設定 `hapbeat-scene.json` から `session.json` を作り、cue 表と突き合わせる
    （表に無い cue、take の `expect` / `allow`、ループの列、`--require-all`）。`--build` で
    続けて `scene build`、`--lib-only` で `viewer-lib.json` だけを書き直す。
  - `scene check`: 既存の `session.json` を cue 表と突き合わせる。
  - `scene guide` / `scene template`: AI エージェント向けの手順書と、ログを書くテンプレート
    （Unity C#・Unreal C++・JS）。
  - どの命令も `--json` で結果を 1 つの JSON にして出す。
- `scene build`: `session.json` の `takes`（台本の区切り）を検証する。

- ストリームを別のストリームに奪われたクライアントへ `stream_displaced`
  （`{"stream_id", "targets": [ip…], "by": <新しい stream_id>, "same_client": bool}`）を送る。
  どのデバイスも持っていないストリームの DATA / END には、そのストリームにつき 1 回だけ
  `stream_ack` の `status: "no_session"` を返す。
- ストリームの開始・終了・奪取をログに出し、`health:` 行に持ち主のいない DATA / END の数
  （`stream_orphans`）を加えた。イベントループが 2 秒以上止まったら、その時点のループの
  スタックをログに出す（最短 1 分間隔）。

### Changed

- 素材の強さの名前を `intensity` から `clip_gain` に変えた（DEC-103）: cue 表・一覧（`inventory.json`）の
  キー、`cues validate` のメッセージ、`cues scan --unity` が読む Unity の `_cachedManifestClipGain`。
- `stream_begin` の `gain` が 0〜1 の外か数でない時は、`stream_ack` の `status: "error"` で拒み、
  本体へ何も送らない（本体はその BEGIN を拒む）。クライアントは `gain` を省くか 1.0 を送り、
  強さは PCM に掛ける（hapbeat-contracts `specs/helper-streaming.md`）。

### Fixed

- Windows の自動起動タスクが優先度「通常未満」で動き、PC が重い時にイベントループが
  数秒〜20 秒以上止まっていた。`start` は通常未満で起動されたら自分の優先度を通常に上げ、
  `install-service` はタスクを優先度 4（通常）・異常終了時の再起動つきで登録する。
- stream-v2 のデバイスへの STREAM_END を 100 ms 間隔で計 3 回送る（1 パケットの喪失で
  デバイスが再生中のまま残っていた）。旧ファームには遅れた END を拒めないため 1 回のまま。
- STREAM_END / DATA の宛先を、payload に明示の `targets` / `ip` が無い時はそのストリームが
  持つ全デバイスにした（アドレス文字列の `target` だけの時に END が届いていなかった）。
- 待っている間にリースを失ったデバイスが、`stream_ack` の `targets` に開始済みとして
  入っていた。`deferred` に入れる。
- 探索 PING（ネットワークアダプタの列挙を含む）をイベントループの外で送る。

## [0.5.0] - 2026-10-07

### Added

- 長時間稼働の診断用に、10 分ごとの `health:` 行（接続数・ストリーム数・デバイス数・
  PONG 数・機器ごとのストリーム方式・log_tail スレッド数・スレッド数・タスク数・
  イベントループ遅延の最大値）と、イベントループが 250 ms 以上止まった時の警告
  （最短 1 分間隔）をログに出す。

- **素材台帳（`hapbeat-helper materials`）を追加した**。フリー素材サイトからダウンロードした
  音声ファイルの出典（配布サイト・元ページ URL・ライセンス）を、ファイル内容の SHA-256 で
  紐づけて記録する。`materials ingest` は Downloads（既定、`--dir` で変更）の音声と zip 内の
  音声を `~/HapbeatMaterials/store/` へコピーし（元ファイルは残す）、Windows の
  `Zone.Identifier` から元ページを読む。ライセンスは `sites.json`（サイト規則）と個別上書きから
  毎回解決する。`list` / `show` / `set-license` / `credits`（CREDITS.md 生成）/ `where` を追加。
  daemon に WS `material_lookup` / `material_register_derived` / `material_credits` を追加した
  （既存メッセージの挙動は変更なし）。config `materials_watch_downloads = true` の時だけ daemon が
  Downloads を 10 秒ごとに見て新規ファイルを自動取り込みする（既定 off）。

- **`hapbeat-helper mcp`（AI エージェント向け MCP サーバー、stdio）を追加した**（DEC-078）。
  Claude Code / Codex から Studio の AI 試行（ガイド・知識ベースの参照、試行の投稿、
  試聴、採用、知見の提案、評価待ち）をツールで操作できる。各ツールは稼働中の daemon
  経由で、エディタでフォルダを開いている Studio タブへ中継され、処理は Studio が行う。
  optional extra `hapbeat-helper[mcp]`（`mcp>=1.2`、SDK 1.x / 2.x の両方に対応）が必要。
  daemon には中継メッセージ `agent_endpoint_register` / `agent_endpoint_unregister` /
  `agent_request` / `agent_response` を追加した（既存メッセージの挙動は変更なし）。

- **Studio からのストリーム再生が stream session v2 のファームに対応した**（DEC-074/075）。
  PING を 16 バイト（client incarnation 付き）にし、応答の HBS2 tail で機器ごとに判定する。
  v2 ファームには boot id / lease ticket / generation 付きのパケットを待ちなしで送り、
  v2 に対応していない旧ファームには従来の v1 形式と 300 ms の END→BEGIN 待ちで送る
  （旧ファームの利用者に影響しない）。未判定の機器は開始時に PING して最大 0.4 秒待ち、
  応答が無ければ送らない（`stream_ack` の `deferred`）。別アプリに受信許可を取られた
  機器は、ユーザーが再生を始めた時だけ新しい incarnation で取り直す。

- **`hapbeat-helper ota <target> <bin>`** を追加した。dev ビルドのファームを Studio を
  開かずに CLI から流せる。`<target>` は IP またはデバイス名（名前の解決には稼働中の
  helper が要る）。helper が動いていれば WS 経由（per-IP ロック・OTA 排他と協調）、
  動いていなければデバイスへ直接ストリームする。送信前に app image を検証し、
  merged image (`firmware_full_serial.bin`) は弾く。終了コードは 0 成功 / 1 OTA 失敗 /
  2 引数・宛先エラー。
- **PLAY (0x01) に `pan` を追加した**（DEC-055、-1.0 左 / 0.0 中央 / +1.0 右）。
  `preview_event` の payload に任意フィールド `pan`（既定 0.0）を受け、送信時は
  `[-1, 1]` にクランプして常に付与する。STOP / STOP_ALL は変更なし。
- BandWL v4 PWM 実験ファーム向けに `set_pwm_bias` / `pwm_tone` / `set_volume` /
  `pwm_status` / `pwm_probe` を中継し、`get_info` の `haptic_pwm` を透過するようにした。

### Fixed

- **旧ファームの機器でループ再生すると、2 周目以降が半分ほど欠ける問題**を修正した
  （この版の stream v2 対応で入った退行）。旧ファーム向けの 300 ms の END→BEGIN 待ちを
  WS の受信処理ごと止めて実装していたため、待ちの間は同じ接続のメッセージ（v2 機器宛ての
  DATA も含む）がすべて止まり、明けた瞬間に溜まった DATA を一斉に送っていた。旧ファーム
  （0.4.0）はこれを取りこぼし、END 直後に再開した 2 本目は 32 パケット中 16〜17 しか
  届かなかった。待ちの間はその旧ファーム機器宛てのパケットだけを溜め、BEGIN 後に到着間隔
  どおり送る（その機器は最大 0.3 秒遅れて鳴る）。v2 機器と他の機器は待たない。
- **ログ購読（`subscribe_logs`）の解除直後に再購読すると、止められない log_tail スレッドが
  残る問題**を修正した。止めた側のスレッドが終了時に、後から作られたスレッドの登録まで
  消していた。残ったスレッドは Studio を再読み込みしても止まらず、デバイスの単一 TCP 枠を
  後続の log_tail や Studio のコマンドと奪い合い続け、helper を再起動するまで消えなかった。
  終了時は自分の登録だけを消す。再接続待ち（1〜4 秒）も解除で即座に終わる。
- PONG の `volume_wiper` の次のバイトを `volume_steps` として読んでいたのを削除した。
  そのバイトを送るファームは無く、v2 ファームでは lease tail の先頭 `H`(72) を
  段数と誤読していた。段数は従来どおり `get_info` から取る。
- `python -m hapbeat_helper` が終了コードを捨てていたのを修正した（常に 0 を返していた）。
- Windows の日本語コンソール (cp932) で、`—` を含むメッセージを出力するとコマンドごと
  `UnicodeEncodeError` で落ちていたのを修正した。表示できない文字だけを置換する。

- **マルチホーム PC で、mDNS が使えないときにデバイスを発見できない問題**を修正した。
  ブロードキャスト PING の宛先が `255.255.255.255`（limited broadcast）だったが、これは
  **インターフェイスメトリックが最小の 1 本からしか送出されない**。Hyper-V / WSL2 /
  Docker を入れると作られる仮想アダプタは **LAN ケーブルを繋いでいなくても常時
  Connected** で、Windows の既定で Wi-Fi より優先されることがある。この場合パケットは
  Hapbeat のいるネットワークに届かない。
  helper はふだん mDNS で見つけてユニキャストするため表面化しにくいが、
  **ブロードキャスト PING はまさに mDNS が使えない場合のフォールバック**なので、
  同じ穴が空いていた。
  - PING を**ローカルの各サブネット宛て**へ送るようにした。宛先は各 NIC の実プレフィックス
    から算出する（/16 は `x.y.255.255`、/25 は `x.y.z.127` になるため `.255` 決め打ちには
    できない）。同一サブネットに NIC が 2 枚ある場合は宛先で重複排除する。
  - **PONG が返ったサブネットに確定**し、以後のブロードキャストをそこへ向ける。
    設定項目は増やしていない。
  - **確定は外れる**（contracts message-format.md §2.1）。ブロードキャスト PING の送信時
    （1 秒に 1 回まで）にインターフェイスを列挙し直し、確定したサブネットが無くなった場合、
    または device TTL（レジストリが offline と判定する 8 秒）を超えてそのサブネットから PONG が
    無い場合に確定を外して全サブネットへ探索し直す。以前は確定が helper の再起動まで続いた
    ため、PC の Wi-Fi を別のネットワークへ切り替えると古いサブネットへ PING を送り続け、
    helper を再起動するまで Studio に新しいネットワークの機器が出なかった。
  - `255.255.255.255` は catch-all として常に候補に残す。SoftAP 構成、インターフェイスを
    列挙できないホスト、単一 NIC 環境は従来どおり動く。
  - **PLAY / STOP のブロードキャストは従来どおり単一宛先**（`send_raw`）。ファームウェア
    v0.3.0 未満は seq 重複排除を持たないため、複数経路へ送ると触覚が 2 回鳴る。
    探索系と再生系で送信経路を分けている。

### Changed

- Browser SDK の endpoint-scoped multi-stream 用に、`stream_begin` の
  `payload.target`（完全 device address）を UDP `STREAM_BEGIN` payload へ
  透過するようにした。BEGIN/DATA/END の `payload.ip` と組み合わせ、複数
  endpoint の同時 session を broadcast せず分離する。
- `ifaddr` を依存関係に明示した。ローカル NIC のネットマスク取得に直接使うため
  （`zeroconf` の依存として以前から入っていたが、それに依存し続ける前提は置けない）。

### 検証

- pytest 196 件通過。
- Hapbeat 実機（duo_wl_v3 fw 0.5.0d10 = stream v2、duo_wl_v3 fw 0.4.0 = 旧ファーム）で、
  単独・同時・同一ストリームへの両方宛て・END 直後の再開のいずれも、送信した 32 パケットが
  両機器に届くこと（`get_stream_debug` の packets / session_v2）を確認した。v2 機器へは
  60 秒ごとの試聴を約 3.5 時間続け、欠落・拒否・アンダーラン 0。`hapbeat-helper ota` で
  fw 0.5.0d10 を書き込めることを確認した。
- duo_wl_v3 / fw 0.3.1 で、PING が全サブネット宛てにファンアウトし、実機の PONG でその
  サブネットに確定、`send_raw` の `<broadcast>` は単一宛先のままであることを確認した。

## [0.4.0] - 2026-08-03

### Added

- 起動時に新しい版が出ているか確認し、あれば 1 行だけ知らせるようになった
  （起動ごと。閉じる操作を要求しない 1 行なので抑制はしない）。
  `hapbeat-helper version` でもいつでも確認できる。
  無効化は `--no-update-check` または `HAPBEAT_NO_UPDATE_CHECK=1`。
  取得は 3 秒でタイムアウトし、失敗しても何も出さない（オフライン運用のため）。

### Changed

- デバイス未選択時の PLAY / STOP も unicast に揃えた。

## [0.3.1] - 2026-08-01

### Changed

- Kit 転送チャンクの送信タイムアウトを 10 秒 → 3 秒に短縮（実測ベース）。

## [0.3.0] - 2026-07-22

### Added

- DuoWL v4 の音声 DSP 系 WS コマンドをデバイスへ中継（`set_*` の persist も透過）。
- DEC-041 のオーディオ設定 3 コマンド + `set_stream_buffer` + `get_info` の audio 透過。
- `set_input_mode`（DuoWL v4 のライン入力 / 出力切替）の中継。

## [0.2.0] - 2026-07-02

### Added

- `preview_event` / `stop` を IP 指定で unicast できるようにした（選択デバイスのみ再生）。

### Fixed

- Windows の ICMP reset (10054) で UDP 受信スレッドが死に、デバイスを全ロストする問題を根治。

## [0.1.4] - 2026-06-17

### Fixed

- 長時間稼働で徐々に遅くなる問題を根治（`_pending_pings` のリーク、高頻度 read poll での
  stuck-slot recovery スキップ）。
- Ctrl+C でのシャットダウンがハングする問題、終了時の ProactorEventLoop ノイズを解消。
- コマンド実行中の `log_tail` 再接続を抑止（TCP スロットの ping-pong を根治）。
- offline 判定の閾値を 5 秒 → 8 秒に変更（デバイス一覧の点滅を解消）。
- クライアントが処理中に切断した場合の `ConnectionClosed` を捕捉。

### Added

- OTA をバックグラウンドタスク化し、接続をブロックしないようにした。
  同一 IP への並行 OTA は fail-fast で弾く。
- editable / ソース実行時は git から版を算出（`dN` 追従）。

## [0.1.3] - 2026-05-26

### Changed

- Kit manifest schema 2.0.0 (DEC-031) 追従。
- `__version__` をパッケージメタデータから取得（ハードコードのフォールバックを撤廃）。
- `get_info` の build 転送、kit manifest のファイル名規約に追従。

## 0.1.2 以前

[GitHub Releases](https://github.com/Hapbeat/hapbeat-helper/releases) を参照。

[Unreleased]: https://github.com/Hapbeat/hapbeat-helper/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/Hapbeat/hapbeat-helper/compare/v0.5.0...v1.0.0
[0.5.0]: https://github.com/Hapbeat/hapbeat-helper/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/Hapbeat/hapbeat-helper/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/Hapbeat/hapbeat-helper/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/Hapbeat/hapbeat-helper/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/Hapbeat/hapbeat-helper/compare/v0.1.4...v0.2.0
[0.1.4]: https://github.com/Hapbeat/hapbeat-helper/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/Hapbeat/hapbeat-helper/compare/v0.1.2...v0.1.3
