# Tree Rings of an Open-Source Project · 一个开源项目的年轮

[![SGLang’s git history as a city of buildings arranged in concentric rings. Open the interactive map.](assets/brand/og.jpg)](https://bbuf.github.io/sglang-rings/?lang=en)

**[Find your buildings](https://bbuf.github.io/sglang-rings/?lang=en)** · [Explore BBuf’s contributions](https://bbuf.github.io/sglang-rings/?u=BBuf&lang=en) · [Watch the film](https://www.bilibili.com/video/BV1VmWL6fEWE)

Enter a GitHub username to find the files that contributor built or changed. The map tracks SGLang’s main branch. Its date links to the exact commit shown. [Latest published snapshot](https://bbuf.github.io/sglang-rings/assets/data/snapshot.json) · [Refresh history](https://github.com/BBuf/sglang-rings/actions/workflows/refresh.yml)

The git history of [sgl-project/sglang](https://github.com/sgl-project/sglang), drawn as a city you can walk around.
Every file is a building, and the more lines it has, the taller it stands. Each month the city grows one ring outward.
Type a GitHub username to find the buildings that person built.
It has sound: press play and the film's score follows the timeline, and hovering or clicking a building plays a note.

把 [sgl-project/sglang](https://github.com/sgl-project/sglang) 的 git 历史画成一座可以随意看的城。
每个文件是一栋楼，行数越多楼越高；每过一个月，城市向外长一环。输入 GitHub 用户名，就能找到这个人盖的楼。
页面有声音：按播放键，影片的配乐会跟着时间轴走；鼠标扫过楼、点楼也会响。

## Links

- `?u=<login>` opens the page on one contributor, for example `https://bbuf.github.io/sglang-rings/?u=merrymercy`
- `?lang=en` or `?lang=zh` sets the language; by default it follows the browser

## How it counts

- The timeline follows the first-parent history of SGLang’s main branch. A merge contributes one step and its changes are measured against its first parent. Dates are UTC.
- Contributors are GitHub accounts, authors and co-authors. Bots and AI accounts are left out. A commit whose email is not linked to an account cannot be matched to a person.
- A building is *built* by you when the file first appeared in one of your commits, and *changed* by you when one of your commits touched it.
- The highlighted ring is the month of your first commit.

## How the city stays current

The date alone cannot distinguish two updates on the same day. At the end of
the timeline, the short SHA links to the revision in the loaded map. Open
**?** to compare that revision with SGLang main. The checked-in weekly
checkpoint can be older than the public deployment.

Run `python3 scripts/check_publication.py` to fetch the public Pages manifest,
verify both versioned bundles against its SHA-256 digests and compare the
published revision with the current upstream SHA. The comparison link pins
both revisions. This uses a public GitHub API request. With `--require-current`,
different revisions return exit code 1. An unavailable or inconsistent
deployment returns 2. A differing SHA can indicate a scheduled update is pending.

时间线末尾的短哈希指向当前地图的提交。在问号菜单里可以对比上游主分支。核验线上内容请看 Pages 发布的快照，仓库里的每周存档可能较早。


GitHub Actions checks SGLang every 15 minutes. When main advances, the job replays new commits, resolves linked authors and co-authors, checks the resulting file paths against Git, and deploys the city and contributor index together. The map displays the upstream commit date. A tab that stays open offers to load new data when another snapshot is available. Scheduled runs can be delayed by GitHub.

地图每 15 分钟检查一次 SGLang 主分支。页面上的日期对应已发布快照所含的最新提交，点击即可核对。影片、博客标记和周边项目保留了原版的历史视角。

The build keeps a small incremental cache and saves a checkpoint to this repository about once a week. The two JS data files and their hashes travel together. The film, blog pins, and surrounding towns belong to the original edition. New project star counts are observations taken at refresh time, and new stable releases use their GitHub publication dates.

To build a local preview, use Python 3.10+, Git and an authenticated GitHub CLI for contributor lookups. From the repository root, run:

```sh
python3 -m unittest discover -s tests
python3 scripts/refresh.py --output _site
python3 -m http.server --directory _site 8000
```

## About

This is the interactive version of the film [《一个开源项目的年轮》](https://www.bilibili.com/video/BV1VmWL6fEWE).
The site serves static HTML, JavaScript and three.js assets. GitHub Actions builds the public data before deployment.
Inspired by @EianLu's film about the growth rings of a city. The page and the film are code written by Claude Fable 5.2.
