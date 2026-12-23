# MonoForge 用の OrcaSlicer

[MonoForge](https://github.com/aziogroup/mono-forge)(自作ツールチェンジャー機の自前クラウド)から CLI で呼ぶのと、PC のクライアントとして使うための、OrcaSlicer の Fork。
本家は [OrcaSlicer/OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer)。ライセンスは本家と同じ AGPL-3.0。

## ブランチ

| ブランチ | 中身 |
|---|---|
| `main` | 本家の `main` をそのまま追う。ここには何もコミットしない(GitHub の「Sync fork」で更新する) |
| `monoforge` | 実際に使うブランチ。本家の安定版タグ(今は `v2.5.4`)の上に、自分たちの変更を積む |

本家の `v2.5.4` との違いは、このフォルダー、`.github/workflows/monoforge_build.yml`、下の「変更の記録」にあるパッチだけ。

本家のファイルで触っているのは 3 つ:

- `src/libslic3r/Print.cpp`: プライムタワーを、高さ付きの衝突ボリュームとも比べる
- `src/OrcaSlicer.cpp`: CLI で、衝突ボリュームを通る G-code ができたら失敗で終わる
- `.github/workflows/build_orca.yml`: ビルド後に流す外部の回帰テスト([orca-test-repo](https://github.com/OrcaSlicer/orca-test-repo))を、`monoforge/ORCA_TEST_REPO_REF` のコミットに固定する 2 行。このテストは本家の `main` に合わせて更新され続けるので、固定しないと古いバージョンの上では落ちる

## ビルドとリリース

`monoforge` ブランチへ push(または PR)すると、`MonoForge build` が走る。
本家のビルド手順(`build_check_cache.yml` → `build_deps.yml` → `build_orca.yml`)を、Linux x86_64 と Windows x64 だけ呼んでいる。
依存ライブラリーのビルドはキャッシュされるので、時間がかかるのは `deps/` を変えたときと初回だけ。

ビルドのあと、できたプログラムで `monoforge/tests/keepout_cli.py`(下の「変更の記録」の確認)を Linux と Windows の両方で流し、Linux では回転付きのスライスも 1 回流す。手元でも確かめられる:

```sh
python monoforge/tests/keepout_cli.py path/to/orca-slicer
```

リリースを出すには、`monoforge/RELEASE` のタグ名を上げて `monoforge` へマージする。
ビルドが通ると、その名前のリリースが無ければ作られて、Linux の AppImage と、Windows のインストーラーと zip が載る。Windows 版には署名が無いので、初回に SmartScreen の警告が出る。

- タグ名は `v<本家のバージョン>-mf.<連番>`(例 `v2.5.4-mf.1`)
- ファイル名は本家と同じ(`OrcaSlicer_Linux_AppImage_Ubuntu2404_V<バージョン>.AppImage`、`OrcaSlicer_Windows_Installer_V<バージョン>_x64.exe`)

## MonoForge から使う

```sh
ORCA_REPO=aziogroup/mono-forge-slicer ORCA_TAG=v2.5.4-mf.1 ORCA_VERSION=2.5.4 \
  scripts/setup-orca.sh /opt/orca-slicer
```

## 本家の新しいバージョンに上げる

1. GitHub の画面で `main` を「Sync fork」する(タグは `git fetch upstream --tags && git push origin --tags` で持ってくる)
2. `monoforge` に新しいタグをマージする: `git checkout monoforge && git merge v2.6.0`
3. コンフリクトを直して、`monoforge/RELEASE` を `v2.6.0-mf.1` に、`monoforge/ORCA_TEST_REPO_REF` を新しいバージョンのリリース日時点の orca-test-repo のコミットにして PR を出す

自分たちの変更は、本家のファイルを直接書き換えるより、できるだけ新しいファイルやオプションとして足す。マージのたびのコンフリクトが減る。

## 変更の記録

- `v2.5.4-mf.1`: 本家 `v2.5.4` へ上げた。Windows 版のビルドを足した。次の変更を足した
  - 本家 2.5.0 から、高さの範囲を付けた衝突ボリューム(プリンターの設定の `bed_exclude_volumes`、画面では「ツールヘッド衝突ボリューム」)が使える。ツールチェンジャーでは、待機中のツールの下(ベッドの手前)が、ある高さから上で使えない。それをこの欄に書く
  - 本家は、プライムタワーを「全部の高さで使えない範囲」としか比べず、高さ付きの範囲に入るタワーをそのまま刷る G-code を出す。タワーを作り終えた所で、タワーの上の端の高さと比べて、入っていればスライスを止めるようにした(`src/libslic3r/Print.cpp` の `Print::_make_wipe_tower`)
  - 本家は、衝突ボリュームを通る動き(スカート、風よけ、自分で書いた G-code など)を警告にするだけで、CLI は成功で終わる。終了コード -102(`CLI_GCODE_PATH_IN_UNPRINTABLE_AREA`)で終わるようにした(`src/OrcaSlicer.cpp`)。画面では、本家と同じ警告のまま
  - 下の CLI の回転のクラッシュは、本家 2.5.4 で直っているので、修正を外した

- `v2.4.2-mf.1`: 本家 `v2.4.2` + ビルドとリリースの仕組み + 次の修正
  - CLI で `--rotate` / `--rotate-x` / `--rotate-y` を付けると SIGSEGV で落ちるのを修正(`src/slic3r/GUI/PartPlate.cpp` の `PartPlate::check_outside`)。
    回転のあと物体がベッドより下にはみ出した状態で配置の計算に入ると、画面(`Plater`)から造形高さを取りに行くが、CLI には画面が無いので null を触っていた。
    CLI のときはプレート自身の高さを使うようにした。同じファイルの他の場所は、もともと `m_plater` が null かを見ている
