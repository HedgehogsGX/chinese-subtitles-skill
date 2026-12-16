# Glossaries — index and routing

Each file here is a full EN→简体中文 glossary for one game. They exist because
machine translation gets game jargon wrong in a way that is invisible unless you
already play the game, and wrong in the same places every time: `fortress` vs
`stronghold`, `mod` as three unrelated things, `bastion` as 棱堡.

**Read the index below, pick the one glossary that matches the video, and read
its 字幕使用原则 section in full before translating anything.** That section is
short and it is where the per-game conventions live — which names stay in
English, which official translation to prefer, which two words must never be
conflated.

Do not read a whole glossary. `warframe.md` alone is over 3,800 rows. Read the
principles section, then the sections the video actually touches, then grep for
individual terms as they come up:

```bash
grep -n "tap-strafe" references/glossaries/apex.md
```

## What is here

| Game | File | Rows | Scope as written | Last verified |
|---|---|---|---|---|
| Apex Legends | `apex.md` | 1,235 | 国际版，补充至赛季 31「破译天机」 | 2026-12-17 |
| Warframe | `warframe.md` | 3,873 | 国际服，补充至更新 45《Tau》 | 2026-12-17 |
| osu! | `osu.md` | 429 | 四个模式 + lazer/stable | 2026-07-26 |
| Minecraft 速通 / MCSR | `minecraft-mcsr.md` | 358 | 1.16.1 RSG + MCSR Ranked | 2026-09-21 |
| StarCraft / 星际争霸 | `starcraft.md` | 761 | 星际2 虚空之遗天梯（5.0 版本线）+ 母巢之战 | 2026-09-22 |
| Counter-Strike / 反恐精英 | `counter-strike.md` | 884 | CS2 国际服 + 完美国服差异，9 张图逐点报点 | 2026-09-23 |
| ARC Raiders | `arc-raiders.md` | 1,226 | 简中客户端 1.47.0 + 2.0「霜痕小径」新增内容；最早 6 张图全部官方地点名，彭多拉山口部分地点 | 2026-10-09 |
| Dead by Daylight / 黎明杀机 | `dead-by-daylight.md` | 1,730 | 简中客户端 6.1.0 + 官方简中补丁说明至 10.2.2；44 杀手、54 逃生者、全部 321 技能 | 2026-10-22 |

## Which sections to read

**`apex.md`** — 身法 videos are the common case, and §3 身法与移动 is the section
that matters most; it is also the one auto-captions destroy. Add §5 for hero and
ability names, §6 for weapons and attachments, §10 for map POI names (all 128 HUD
locations have settled Simplified names — do not invent one), §12 for the
misreading list. Check 赛季 30–31 新词与旧版辨义 for current callouts and the Bloodhound rework.

**`warframe.md`** — the three index sections at the end (§30 MOD, §31 武器, §32
灵化) are lookup tables, not reading material; grep them. For a build or farming
video read §5 MOD/配装, §7 货币资源, §8 任务类型. For Narin and Tau, start with 更新 44–45 新词与辨义. For lore or update coverage read
§13 阵营敌人, §20 Warframe: 1999. §26 国服名称混用警示 matters whenever the video
might touch the Tencent build — 国际服 and 国服 have entirely different Warframe
names and mixing them is the signature mistake.

**`osu.md`** — §1 modes and clients first (`standard` ≠ `stable` traps most
translators). Then the mode the video is about: §5–6 for osu! standard patterns
and play styles, §7–8 for mania key patterns, §9 taiko, §10 catch. §4 for mod
abbreviations, §12 for tournament vocabulary, §14 for the misreading list. Check 赛季 30–31 新词与旧版辨义 for current callouts and the Bloodhound rework.

**`minecraft-mcsr.md`** — read §1 categories and timing and the warning at the
top about how much of this the Chinese community just says in English. Then §3
the run structure, and whichever of §4–8 the video covers. §13 is the misreading
list, and `fortress` / `stronghold` is the single highest-frequency error in the
whole file.

**`starcraft.md`** — read the warning at the top first: StarCraft has three
competing sets of Chinese names (current SC2 official, the old Aomei Brood War
localisation, and caster slang), and 字幕使用原则 2–3 say which one a given
video gets. Then the unit, building and ability sections for the races on
screen — §3–5 Terran, §6–8 Zerg, §9–11 Protoss — and §15 for build orders and
strategies. A Brood War video goes to §12 instead. §20 is the misreading list;
`storm` (闪电, never 风暴) and `Marauder` (劫掠者, never 掠夺者) are the two that
catch translators every time.

**`counter-strike.md`** — read the warning at the top: Valve's official Simplified
names, Perfect World's 国服 overrides (T阵营, 精准打击), and the community layer,
which is the only one usable for callouts. For any match, POV or tutorial video
§9 is the section that matters: one table per map, covering the seven Active Duty
maps plus Overpass and Train. Find the map first — Short, Heaven, Window and
Connector are different spots on different maps. §4–5 for weapons and utility,
§6–7 for aim and tactics jargon, §12 for skins, §14 for the misreading list. Check 赛季 30–31 新词与旧版辨义 for current callouts and the Bloodhound rework.
`headshot` is 爆头, never the 国服 精准打击.

**`arc-raiders.md`** — every 字幕首选 comes from the game's own Simplified Chinese
(client strings up to 1.47.0; Embark's Chinese announcement and the 2.0 game data
for the Frozen Trail update), so never translate a name the game already has. Read
字幕使用原则, then §6 for places (every official location on the first six maps
plus extraction points; Pendola Pass, added in 2.0, only has the places quest text
names) and §7 for ARC machines. §8–11 for weapons and items, §12 for the skill tree
(rebuilt in 2.0, with the removed skills kept for older videos), §15 for the
misreading list: Topside is 上层, Raider is 奇袭者, the map Pendola Pass is
彭多拉山口 while 霜痕小径 is the update's name, and several weapon names
circulating online (琶音, 叛徒, 均衡器) are Traditional-client or fan names, not the
Simplified client's.

**`dead-by-daylight.md`** — names come from the client's own Simplified Chinese
(full 6.1.0 extraction) and, for everything added since mid-2022, from Behaviour's
official Simplified Chinese patch notes on Steam. Read 字幕使用原则 first: Survivor is
逃生者 (never 幸存者), Hatch is 地道, Obsession is 血祭品, and status effects have fixed
names (Exposed 危险, Broken 不治, Hindered 减速). Principle 5 matters for anything
older: in 9.4.0 (2026-01-28) six perks were renamed when the Halloween licence
ended (Decisive Strike → Will to Live, 果断反击 → 求生意志), so pick the name by the
video's date. Then §6 for killers (official title, real name, power, and the
community nickname), §8 for perks (alphabetical, grep them), §9 for power
mechanics, §3–4 for match mechanics and status effects, §13 for slang
(屠夫, 人类, 修机, 遛屠夫, 守尸, 打针对, 三连), §14 for the misreading list. Check 赛季 30–31 新词与旧版辨义 for current callouts and the Bloodhound rework.

## When the video has no glossary here

Most videos will not. That is the normal case, not a failure:

- **Another game.** Say so up front, translate against whatever official
  Simplified names you can verify, and keep a list of the terms you had to decide
  on. Offer that list at the end — it is the seed of the next glossary file.
- **Not a game at all.** Talks, vlogs, documentaries, tutorials. Skip this
  directory entirely; the caption style rules in `SKILL.md` still apply, and they
  are the part that actually determines whether the output looks right.

Never guess a Chinese name and present it as official. If it is not verified, use
a descriptive translation and say in your handoff that it is not an official name.

## Adding a glossary

Drop a `<game>.md` file in this directory and add a row to the table above. The
eight existing files share a shape worth copying, because it is what makes them
usable mid-translation rather than only as reading:

- YAML frontmatter with `source_scope` and `updated` — scope matters because
  game terminology is version-dependent, and a glossary without a date silently
  rots.
- A `字幕使用原则` section near the top: the numbered conventions for this game.
- Term tables with the columns **英文或缩写 | 字幕首选 | 中文社区常见说法 | 说明**.
  The third column is the point. Official names are findable; knowing that 弹幕
  says 猪堡 for a bastion remnant, and that it belongs in a stream clip but not
  in a tutorial, is not.
- A 最容易误译的词 section — the words that look translatable and are not.
- A sources section, separating official from community, so a later reader can
  tell which rows are authoritative and which are observed usage.

These eight came from `HedgehogGX's Vault/Atlas/`. When a glossary is updated
there, copy it here again — this directory is the published copy, not the
working one.
