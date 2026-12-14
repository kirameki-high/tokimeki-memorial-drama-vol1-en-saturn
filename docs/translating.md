# Translating

> Carried over from the Vol. 3 project, whose pipeline Vol. 1 reuses. The file formats, formatting rules
> and general style rules apply as written. The story summary and character notes, and the parts about
> Disc 2 and the proofreading minigame (`articles.py`),
> are Vol. 3 only: *Nijiiro no Seishun* is one disc, follows Saki Nijino and has no minigame articles.

Everything a translator edits is in `translations/`. You don't need to know anything about the game's
internals: edit the English, rebuild, play.

## The files

| File | What it holds |
|---|---|
| `script.tsv` | All story text, menus, choices and letters: **one row per unique Japanese line** (13,407 rows). The same English is used everywhere that Japanese line appears. |
| `voice.tsv` | The subtitles of **voiced lines**. A voiced line shows the text stored in its voice clip, not the script line, so it has its own sheet: one row per unique clip text (4,878 rows). |
| `names.tsv` | The speaker name tabs shown above the text box (Japanese tile → English name). |

The `.tsv` files are tab-separated text in UTF-8. Open them in LibreOffice Calc, Google Sheets or Excel
(import as *tab-separated, UTF-8*, and make every column *text* so nothing gets turned into dates or numbers),
or in any text editor. Save them back as tab-separated UTF-8, with the same columns in the same order.

### script.tsv columns
| Column | Meaning |
|---|---|
| `id` | Row number. |
| `japanese` | The original line. **Don't edit**: the patcher finds each line on the disc by this text. |
| `english` | **The translation.** Leave it empty to keep the Japanese line. |
| `speaker` | Who says it (English tab names), when the script names a speaker. |
| `kind` | `dialogue` (text box; wrapped and paged automatically) or `fixed` (menus, choices, letters: see below). |
| `max_bytes` | For `fixed` lines: the English must fit in this many characters. |
| `occurrences`, `first_seen` | How many times the line appears, and where first (`disc/file#line`). |
| `voice_text`, `voice_note` | For voiced lines: the clip's own text (see voice.tsv) and how the clip relates to the line. |

### voice.tsv columns
`id`, `voice_text` (the clip's Japanese subtitle, ` / ` between its pages; don't edit), `english`,
`speaker`, `clips` (how many clips show it), `script_text` (the script line(s) it belongs to), `first_seen`.
Rows whose id is `d2` are clip texts that only exist on Disc 2. A voiced clip with no English here falls
back to the English of its script line(s).

## Writing the English

- **Line breaks are automatic.** Dialogue is wrapped to the text box (3 lines a page, about 30 characters a
  line, measured with the game's own proportional font) and split into pages at sentence ends.
  - `|` forces a line break; `||` forces a new page. Use them only when the automatic layout looks wrong.
- **Plain ASCII only**: letters, digits, the usual punctuation. No curly quotes, accents or em-dashes
  (use `--`), no Japanese characters except inside name variables.
- **Name variables**: keep `#高見#` (player's family name), `#公人#` (player's given name) and
  `#館林さん#` (what the player calls Miharu) exactly as they are. `{SURNAME}` and `{NAME}` also work as
  shorthand for the first two. Voice subtitles can't show name variables.
- **`fixed` lines** (menus, choices, letters) stay where they are in the script file, so the English must fit
  in `max_bytes` characters. The build leaves an overlong one in Japanese and says so.
- Raw control codes are written `{xx}` (two hex digits); keep any you find in the Japanese.
- Each script file has a size limit (about 101.9 KB). If a scene's English gets too long the build prints
  `OVER SIZE CAP`: tighten that scene's lines.

### articles.py
Each article is a list of paragraphs, one per page. A deliberate typo is written `{typo|correction}`: the
player finds the typo, and the correction is drawn in red ink. Each page must keep **the same number of typos
as the Japanese page** (the game has one hit area per typo), in reading order. The remarks the characters
make about each typo are ordinary script lines (scene GAME06) in `script.tsv`.

## Rebuild and test

```bash
python patch.py "path/to/your/game folder" -f
```

`-f` replaces the English discs from your last build. It takes a few minutes per disc. Then play the new
`.cue` in an emulator. To build one disc only, give its `.cue` instead of the folder.

The build report lists, per disc: how many script lines are in English, any script file over its size cap,
any `fixed` line too long to fit, and how many voice clips got English subtitles.

## Starting a new translation

To retranslate from scratch (for example a human translation instead of this machine-assisted one), you can
simply edit the `english` column in place, or clear it and start over: an empty cell keeps the Japanese, so
the game stays playable while the work is in progress.

To get fresh, empty sheets straight from your discs (also useful to see every line in script order):

```bash
python tools/extract_script.py "Disc 1 (Track 1).bin" "Disc 2 (Track 1).bin" -o work
```

This writes `work/script.tsv` and `work/voice.tsv` (same layout, `english` empty) and
`work/script_lines.tsv` (every line of every script file in order, with its file and index, which helps
when you need the context of a line). `work/` is git-ignored.

## Making a release

Build both discs, then make the xdelta patches and their checksums:

```bash
python tools/make_xdelta.py "Disc 1 (Track 1).bin" "English/Disc 1 (Track 1).bin" "Disc 2 (Track 1).bin" "English/Disc 2 (Track 1).bin"
```

Upload `patches/*.xdelta` and `patches/checksums.txt` to a GitHub release; don't commit them.

---

## Style guide

The conventions used for this translation. Keep to them, or change them consistently.

### 1. What this game is (for translators)

- Third and last Drama Series title (Konami, KCEJ, released April 1, 1999, Saturn and PS1).
- Setting: **February, the last weeks of third year at Kirameki High**, up to Graduation Day.
- Main story: the player is on the **graduation anthology committee** (卒業文集委員) with Shiori. He
  confesses to her around Valentine's Day and she answers that she wants to stay childhood friends
  (『幼なじみでいよう』). To get his confidence back he trains for a **full marathon**. A girl who keeps
  calling him by a **"wrong number"**, Miharu Tatebayashi, becomes his phone confidante; she says she has a
  worry of her own (she wants to confess to someone before graduation).
- Two routes: **Shiori** and **Miharu**. Album menu: 詩織のアルバム / 館林のアルバム / 放課後のアルバム.
- **After School mode** (放課後モード): side stories for other girls, each with a mini-game
  (see section 6).
- Tone: quiet, bittersweet, end-of-school-days. Light comedy from Yoshio, Yumi, Rei and Mira.
  Keep the melancholy; don't punch up jokes the original plays softly.

### 2. Global conventions

| Topic | Rule |
|---|---|
| Name order | **Given name first** in English (Shiori Fujisaki), as English fan wikis, VNDB-in-English and the 2022 SNES fan translation do. |
| Romanization | Hepburn, **no macrons, no doubled vowels**: Ijuin (not Ijuuin), Yuko (not Yuuko), Kirameki. Exception: established spelling **Himoo** (紐緒) keeps its "oo". |
| Player name | `#高見##公人#` is the player's family + given name variables (default 高見公人, read **たかみ なおと, Naoto Takami**: confirmed by Japanese Wikipedia's Tokimeki Memorial character list and Niconico Pedia; TV Tropes also gives "Naoto Takami"). Never hard-code the default. In English write given name only where a Japanese line uses the given name (`#公人#`), family name where it uses `#高見#`. Keep the `#...#` markers exactly. |
| Nickname variable | `#館林さん#` (164 lines) is **whatever the player chose to call Miharu**. Treat it as a name slot: never add an honorific or article around it. See 3.2. |
| Honorifics | **Decided (Craig, Dec 7): keep them.** Use -san / -kun / -chan / senpai as in the Japanese, lowercase and hyphenated (Fujisaki-san, Yumi-chan, Nijino-senpai, bare "senpai" when 先輩 stands alone). Characters who use bare names keep bare names. No "Mr./Miss" substitutes. |
| Narration and thoughts | Lines wrapped in （ ） are the protagonist's inner voice. Keep the parentheses; translate in first person, present tense, casual: `（卒業式も晴れるといいな）` → `(Hope it's sunny for the graduation ceremony too.)` |
| Trailing `{n}` | `{n}` at the end of a line is the game's trailing pause/ellipsis feel (…). Render as "..." in English when the Japanese clearly trails off; keep the `{n}` code itself where the reinsertion tool needs it. |
| Quotes | 「」 → "double quotes"; 『』 → 'single quotes' inside dialogue, *or* double quotes for titles. Article and book titles in the anthology: double quotes. |
| Stage directions | Some lines carry voice-recording notes: （照れ） (embarrassed), （回想） (flashback), （OFF）, （渋々） (reluctantly), （耳元でささやく）, （ガチャSE）. **[Tech thread?]** check in the emulator whether these show on screen. If they do not, leave them as-is; if they do, translate as short italic-style asides or drop per a decision. |
| Button names | Lines exist for both Saturn (A/B/C, L/R) and PS1 (○ △ □, L1/R1). Translate both; keep the button names exactly as each platform labels them. |
| Typos on purpose | The **proofreading mini-game** (校正ゲーム) contains deliberate wrong kanji (e.g. 綺術部, 美行部 for 美術部). These must become deliberate **English typos** of the same kind, not "fixed". |
| Length | Target about 40-45 Latin characters per box line (see note 04). Prefer short, natural phrasing over literal. |

### 3. Main characters

#### 3.1 Shiori Fujisaki (藤崎 詩織, Fujisaki Shiori) — heroine
- Voice: Mami Kingetsu. Childhood friend and next-door neighbor of the protagonist. Top student, athletic,
  beautiful, the most popular girl at Kirameki ("the school's idol"). Trademark **yellow hairband**
  (ヘアバンド; there is a whole conversation topic about it). Best friend of Megumi, whom she calls **Meg** (メグ).
- In this game: co-member of the anthology committee; gently turns down his confession, then waits outside
  every morning **with a towel** for his marathon training and tells him how, as a little girl, she always
  cheered him on (the tree-climbing story).
- Speech: warm, poised, natural feminine Japanese (〜わよね, 〜なの, ふふ). Calls him **あなた**, which
  is intimate-neutral here, not cold: render as "you", never "dear". He calls her **詩織** by default.
- English: articulate, gentle, a little teasing; complete sentences; never gushy, never slangy.
  "Fufu" → a soft "Heh" or describe nothing; prefer cutting the giggle to writing "fufu".
- Nickname menu (GAME07): 藤崎さん / 詩織ちゃん / シオリン / 詩織. Proposed: "Fujisaki-san" /
  "Shiori-chan" / "Shiorin" / "Shiori". She always talks him back into plain "Shiori".

#### 3.2 Miharu Tatebayashi (館林 見晴, Tatebayashi Miharu) — heroine
- Voice: Shiho Kikuchi. Class **3-J**, birthday **March 3**. The franchise's famous "hidden" girl: fell for
  the protagonist on the entrance-ceremony day, never confessed, keeps "bumping into" him by accident.
  Loves koalas; her hair is styled in two buns like koala ears, which she calls her **"koala hair"**
  (コアラヘアー). In earlier games the player rarely learns her name; here she finally gets a route.
- In this game: makes "wrong number" calls (間違い電話) that turn into regular talks; becomes his
  confidante and cheers on his marathon; she has her own worry about confessing before graduation.
  The irony that she is the one she is describing should stay readable.
- Speech: soft, a bit shy, friendly; casual with him (〜だよ, 〜かな, 照れちゃう). Calls him **あなた**.
  Stutters when flustered (わ、私も…). Not as polished as Shiori, more girlish and earnest.
- English: shy-cheerful, short sentences, keep the stammers ("I-I didn't think..."), light hedging
  ("kind of", "I guess"). Avoid making her sound like a stalker; the game frames her as sweet.
- Nickname menu (GAME1C): 館林さん / 館林 / ミハリン / 見晴. Proposed: "Tatebayashi-san" /
  "Tatebayashi" / "Miharin" / "Miharu". The chosen one fills `#館林さん#`, so whichever form wins must also
  read well mid-sentence ("Hi, Miharin.").
- **Not Miharu: 栗林みえ, Mie Kuribayashi (settled, high confidence).** The dump shows "館林みえ", but that is a
  glyph misread: Japanese Wikipedia lists **栗林みえ** as a separate idol character from the Drama Series,
  and her show titles are puns on "Kuri": 「栗林みえのクリクリトーク!!（仮題）」 → "Mie Kuribayashi's
  Kuri-Kuri Talk!! (Working Title)", and 「栗林みえのクーリーメイククラブ」 → "Mie Kuribayashi's Cooly Make
  Club" (exact pun **to settle in the pilot**). She is a radio idol the boys meet at the ski lodge, and Shiori teases him
  about being a fan. Glyph 1524 in `glyph_table.tsv` (mapped 館, 20 uses) is really **栗**; see section 8.

#### 3.3 The protagonist (default 高見 公人, Naoto Takami)
- Unvoiced. Third-year, class **3-A** (A組). Gentle, a bit self-deprecating, stubborn ("I won't give up").
  First person **俺**: casual male voice in English ("Guess I'll...", "Man, ..."), no heavy slang.
- Inner monologue in （ ） is frequent (1,174 lines start with （): keep it wry and brief.

#### 3.4 Yoshio Saotome (早乙女 好雄, Saotome Yoshio) — best friend
- Voice: Yuji Ueda. Loud, nosy, girl-crazy information broker with data on every girl (including the
  running gag of **three sizes**, スリーサイズ). Older brother of Yumi. Calls the protagonist **お前**.
- English: brash, fast, jokey best-friend voice ("Dude", "C'mon", "Listen up"); his series catchphrase
  is 「チェックだ、チェック!!」 ("Gotta check it out!" / "Check it, check it!!") if it appears.

### 4. After School mode and supporting cast

| Character | English name | Notes for voice |
|---|---|---|
| 鏡 魅羅 | **Mira Kagami** | Haughty "queen" act with the **ほーほほほ** noblewoman laugh ("Oh-ho-ho-ho!"); secretly poor and caring for many little brothers. Mixes 〜ですわ with plain speech. Side story: modeling **audition**, aerobics mini-game. Has a trio of devoted followers. |
| 清川 望 | **Nozomi Kiyokawa** | Swim team ace and **Japanese national record holder** (水泳の日本記録保持者); birthday Dec 3, 163 cm. Tomboyish: first person 私 but boyish endings (〜ぜ, 〜だろ, 何だよ, よせよ, じゃないか); calls him **君**. Secretly likes flowers and ribbons but brushes off compliments ("Me, cute? Cut it out.") and gets flustered when stared at (何ジロジロ見てるんだよ). Practical coach-like pep talk ("Relax, you'll be fine!"). English: casual, sporty, blunt, contractions, "C'mon", "Quit it"; she still says "I", never crude. Side story: apology, backstroke challenge, slump, swimming mini-game. Profile per Craig's wiki link + GAME09 lines. |
| 早乙女 優美 | **Yumi Saotome** | Yoshio's little sister, 2nd year. Refers to herself **in the third person** ("Yumi thinks..." keep it!), calls him **先輩**, calls Yoshio **お兄ちゃん** ("big bro"). Gamer (wants "Gradius VII" for her birthday, Taurus), basketball club. Pouty ("Boo!"). Side story: learning to cook for her brother; cooking mini-game. |
| 秋穂 みのり | **Minori Akiho** | 2nd-year soccer club manager, worships Saki ("legendary manager"); calls him 先輩. Bubbly, earnest. Side story: fight with **Tomomi** (ともみ), bento-packing mini-game. |
| 美樹原 愛 | **Megumi Mikihara** | Shiori's very shy best friend ("Meg" to Shiori); birthday Sep 5, 150 cm; no club. Afraid to talk to boys ("I-I haven't really talked to boys much..."). Loves animals: Yorkshire terrier **Muku** (ムク, keep "Muku"; bites the player out of jealousy). Speech: soft polite です/ます, nearly every line opens with **あの…** and trails off with **…**, frequent stammers (わ、私, す、すみません), apologizes a lot. English: "Um...", ellipses, polite and tentative ("I think... it's going really well."); keep one stammer at most per line. Side story (GAME0B): nursing an injured crow she names **Kuro** (クロ), "talk to the crow" mini-game (人語ゲーム, "Human Speech Game" **[Craig?]**). |
| 虹野 沙希 | **Saki Nijino** | Soccer club manager, kind and encouraging (がんばって → "You can do it!"), great cook. Here mostly seen through Minori. |
| 伊集院 レイ | **Rei Ijuin** | Rich heir of the **Ijuin zaibatsu** (伊集院財閥), poses as a boy. First person **僕**, calls others **庶民** → "commoner(s)". Laugh はーははは → "Ha-ha-ha-ha!". Pompous, theatrical English ("I daresay"). Butler **Sotoi** (外井). Leaving to study abroad after graduation. |
| 紐緒 結奈 | **Yuina Himoo** | Science-club genius plotting world domination (世界征服ロボ = "world-conquest robot"). Cold, clipped, superior. |
| 如月 未緒 | **Mio Kisaragi** | Frail, bookish, polite. |
| 古式 ゆかり / 朝日奈 夕子 | **Yukari Koshiki / Yuko Asahina** | Comedy duo 「夕子とゆかり」 ("Yuko & Yukari") at the **manzai contest** (漫才大会). Yukari: very slow, ultra-polite (boke). Yuko: trendy slang, the straight man. Class: Yuko 3-I, Yukari 3-F. |
| 片桐 彩子 | **Ayako Katagiri** | Artist and singer; sprinkles English words into Japanese. Her English loanwords can't stand out in an English script (and the font has no italics), so give her a flamboyant, artsy voice instead, with the odd French or Italian word **[Craig?]**. |
| ツヨシ | **Tsuyoshi** | Neighborhood kid / childhood bully in the protagonist's memories. |

### 5. Places, groups and terms

| Japanese | English | Note |
|---|---|---|
| きらめき高校 | **Kirameki High (School)** | Never translate "kirameki". |
| 伝説の樹 | **the Legendary Tree** | A girl's confession beneath it on Graduation Day brings eternal love. Always capitalized, as a proper noun. |
| 卒業文集 / 文集委員 | **graduation anthology** / **anthology committee** | Collection of student essays; "yearbook" is wrong (no photos). |
| 校正ゲーム | **Proofreading game** | Deliberate typos, see section 2. |
| マラソン / フルマラソン | **marathon / full marathon** | |
| 実業団 | **corporate team** | Company-sponsored athletics team (a runner's post-graduation plan). |
| 末賀高校 | **Suega High** | Rival school with a strong soccer club (Japanese Wikipedia). No source found that prints the furigana; "Suega" follows TV Tropes' English character pages (medium confidence). Also 大門高校 **Daimon High**. |
| 中央公園 | **Central Park** (or "the central park") | |
| スポーツセンター | **Sports Center** | |
| 情報誌「メモリアルスポット」 | **"Memorial Spot" magazine** | Town info magazine. |
| 放課後モード | **After School mode** | Menu. |
| 文化祭 / 体育祭 / 修学旅行 | **school festival / sports festival / school trip** | |
| サッカー部 / 水泳部 / 演劇部 / 科学部 / 美術部 / 文芸部 | **soccer club / swim team / drama club / science club / art club / literature club** | "club" for culture, "team" for sports where natural. |
| マネージャー | **(team) manager** | |
| 親衛隊 | **fan club** / "guard" | Mira's followers. |
| バンドコンテスト | **band contest** | |
| シールプリント | **photo sticker booth** (purikura) | |
| 3年A組 | **Class 3-A** | Keep letter classes. |

Mini-game names (GAME00): Marathon Game, Aerobics Game, Cooking Game, Human Speech Game, Bento Packing
Game, Swimming Game, Ski Game, Soccer Game, Guitar Game (song 「日曜の雨のように」 "Like Sunday Rain"
**[Craig?]**), Star Crusher (スタークラッシャー, keep). "Konami Code entered" stays as is.

### 6. Speech-style cheat sheet

| Japanese feature | English rendering |
|---|---|
| Female sentence endings (〜わ, 〜の, 〜よね) | No special markers; carry femininity through word choice and tone, not "~" or "desu". |
| Self-reference by name (Yumi) | Keep third person: "Yumi made this for you, senpai!" |
| Male rough speech (Yoshio, Nozomi's boyishness) | Contractions, clipped phrasing, light slang; no profanity unless the Japanese has it. |
| Ojou-sama speech (Yukari, Mira's ですわ) | Formal, elaborate English ("Oh my, how dreadful."). |
| Stammer 「わ、私」 | "I-I". Keep at most one per line. |
| Laughs ほーほほ / はーはは / ふふ | "Oh-ho-ho-ho!" / "Ha-ha-ha!" / usually omit or "Heh." |
| がんばって | "Do your best", "You can do it", "Hang in there", by context; don't always use the same one. |
| Sound effects in text (ガチャ, ジロジロ) | Translate the meaning ("staring at me"), not the sound. |
