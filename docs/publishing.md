# 从锁定成片到双语发布包

先看完两个语言版本的成片，再分别撰写标题、封面文案和简介。每版直接读取自己的音轨与剪辑时间线。换过旁白、删过停顿或移动过镜头，都需要重新导出该版本的章节。

**让故事在最后一个镜头结束。** 保留自然声或配乐的尾音。调查资料、制作说明、合成旁白声明、模拟画面和音效说明放进发布文案与资料文件。片尾不加资料卡、制作名单、鸣谢或引导关注页面。

## 给下一期准备文案

复制 [太阳神 522 的 editorial.json](../examples/helios522/editorial.json) 到新选题，替换全部题材信息。顶层保留 `zh`、`en` 两个对象，以及共用的 `sources` 数组。每条资料含 `title` 和可打开的 HTTP(S) `url`。逐一核实原文与片中表述，导出程序仅检查链接格式。

| 每种语言的字段 | 用法 |
| --- | --- |
| `title`、`alternates` | 主标题及备选标题数组。分别尝试人物问题、反常细节或原理，保证片中有答案。 |
| `cover`、`cover_alt` | 封面逐行短文案数组。可选的替代文字描述最终裁切中看得见的主体和文字。 |
| `hook`、`description` | 首段用具体情境引出问题，正文说明观众能理解什么。导出时两段会拼在一起，避免重复。 |
| `tags` | 按相关性排序的关键词数组，优先放主题实体。英文多词标签可保留空格。 |
| `disclosure`、`short_disclosure` | 根据实际制作方式填写完整声明和可选短版。短版用于 X 和抖音，省略时复用完整版。 |
| `pinned_comment` | 可选。围绕观众看过的一条线索提问，避免用事故伤亡引导互动。 |
| `platforms` | 可选。用 `x.post`、`douyin.caption`、`bilibili.description` 等字段重写平台文案。各平台可覆盖 `title`、`hashtags` 数组，空数组表示正文不加话题。 |

英文版按英文观众的阅读习惯重写。核对专名、数字和叙述视角。若画面为飞行员从驾驶舱望向客机，替代文字只描述这个视角。乘客戴面罩等细节应由确实呈现乘客的镜头承接。

## 交付目录

每种语言使用独立输出目录。封面由图像步骤生成，`write_pack` 写入 UTF-8 文案及相对路径，不改写图片，不登录平台或上传内容。

| 入口 | 可复制的正文 | 默认封面建议 |
| --- | --- | --- |
| YouTube | `youtube/description.txt` | `covers/wide.jpg` |
| X | `x/post.txt` | `covers/wide.jpg` |
| 抖音 | `douyin/caption.txt` | `covers/portrait.jpg` |
| 哔哩哔哩 | `bilibili/description.txt` | `covers/standard.jpg` |
| 其他平台 | `generic/description.txt` | `covers/square.jpg` |

每个平台目录含 `title.txt`、`cover.txt`、`alt.txt` 和 `hashtags.txt`。封面路径相对于语言目录。话题已拼入正文，粘贴时无需重复添加。YouTube、哔哩哔哩和抖音还会导出 `pinned-comment.txt`，缺省时留空。备选标题在语言目录的 `titles.txt`，各行按优先顺序排列。通用关键词、章节、来源和制作声明分别在 `tags.txt`、`chapters.txt`、`sources.txt` 和 `disclosure.txt`。

接入其他剪辑程序时，按每个语言版本调用一次 `studio.publish.write_pack(editorial, lang, chapters, duration, output)`。其中 `lang` 为 `zh` 或 `en`，`output` 为该语言的目录。以秒为单位传入成片时长 `duration` 和一组 `(起始秒数, 章节名)`。有章节时从零开始，时间递增且全部早于片尾。导出时向下取整到秒，`metadata.json` 的 `chapters[].start` 保留原始精度，`platforms` 记录各平台实际文案和封面路径。重新生成会覆盖同名文本文件，修订时请编辑源文案。

## 定剪与交付副本

第二期把同一章剪成了两种用途。正片直接接下一段，独立预告在观众刚刚理解第一个悬念时收声淡出。下期可按故事选择预告范围。若复用第一章，分别从两种语言的 `chapters.json` 读取下一章起点，先确认最后一句已经说完，再剪预告。用未取整的秒数，避免按发布文案的整秒时间截断尾音。单章或另选片段时手动确认入点与出点。预告配自己的字幕与标题，截取中段时将字幕移回零起点。预告需要另行剪辑，`publish` 负责图文和字幕复制。

画面、配音或章序改过之后，从最终正片重新生成受影响的文件。逐个打开交付目录里的文件，确认修订镜头已经替换，正片和预告各自的音轨、字幕、章节与对应文案一致。全分辨率封面缩到手机列表预览，检查横竖重构后主体是否完整。双语共用主体和色彩，标题按阅读宽度分开排。

## 上传前核对

1. 打开 `checklist.txt` 查看提示。全屏检查封面，再缩到手机列表大小。确认标题可读、主体未被裁掉，上传的视频、字幕、封面、语言一致。
2. 跳转检查章节。按 [YouTube 章节帮助](https://support.google.com/youtube/answer/9884579?hl=en)，从 00:00 开始，至少有三个递增时间码，每章至少十秒。未达条件时保留独立章节文件，YouTube 简介省略时间码。不要为了凑章节拖长样片。
3. [X 视频帮助](https://help.x.com/en/using-x/x-videos) 列出的普通账户范围为 140 秒、512 MB。过长时可发开场预告，在回复里放已发布的正片链接。程序只检查时长和粗略文案长度，文件大小和实际字数以发布页为准。
4. [抖音开放平台视频发布方案](https://open.douyin.com/platform/resource/docs/ability/content-management/douyin-publish-solution) 列出 15 分钟以内、文件不超过 4G。该范围针对这一开放平台入口。使用创作者端时另核对账户可用选项。
5. 复核来源链接、素材使用授权和平台的 AI 内容声明选项。确认无误后，由发布人决定发布版本和时间。
