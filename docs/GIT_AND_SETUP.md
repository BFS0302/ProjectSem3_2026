# 硬件搭建与 GitHub 上传操作指南（中英对照）
# Hardware Setup and Git Upload Guide

> 这份文档只讲**必须你亲手做**的三件事：① 接线采集数据；② 建 GitHub 仓库上传代码并截图留证；③ 录视频。
> 报告、代码、图表、Excel 都已由助手完成，你只需按下面步骤操作，再把两个链接填进封面。
> This file covers the three parts you must do yourself: (A) wiring the sensor, (B) creating the GitHub
> repository and pushing the code while **keeping screenshots of your own Git command history**, and
> (C) recording the demo video. Everything else (report, code, figures, Excel) is already prepared.

---

## 第 A 部分　树莓派 + 土壤湿度传感器接线（动手）

## Part A. Raspberry Pi + soil-moisture sensor (hands-on)

**需要准备：** 树莓派、YL-69/FC-28 土壤湿度探头（带 LM393 比较器板）、一盆植物、3 根母对母杜邦线、5V USB-C 电源、装好 Raspberry Pi OS 的 microSD 卡。

**接线表（FC-28 / YL-69 + LM393）：**

| 树莓派引脚 Pi pin | 信号 Signal | 模块引脚 Board pin | 说明 Note |
| --- | --- | --- | --- |
| 2 | 5 V | VCC | 给比较器和探头供电 |
| 6 | GND | GND | 共地 |
| 7 | GPIO 4 | D0 | 数字输出：湿时为 LOW，程序读这个脚 |
| — | — | A0 | 不接（树莓派没有 ADC，读不了模拟量） |

**校准：** 转动蓝颜色电位器，让检测 LED 在你希望触发浇土的湿度刚好亮起，这就是阈值。

**⚠ 重要安全提示：** 模块接 5V 时，D0 高电平接近 5V，而树莓派 GPIO 只耐 3.3V，**直接接可能烧坏 GPIO**。请用两个 1kΩ 电阻分压后接入，或改用 3.3V 给模块供电并重新校准电位器。

**采集：** 每 30 分钟读一次，连续至少 2 天不浇水。做不到也没关系——作业明确允许用公开数据集或模拟数据，本项目已附 `src/generate_data.py` 生成的模拟数据作为后备方案（报告中已如实注明）。

---

## 第 B 部分　创建 GitHub 仓库并上传代码（你来说"GitHub 没打开"，就从这里开始）

## Part B. Create the repository and push (do this yourself, keep screenshots)

远程仓库名称**必须**是 `ProjectSem3_2025`。The remote repository **must** be named `ProjectSem3_2025`.

### 第 1 步：注册账号、建空仓库
1. 打开 https://github.com，用邮箱注册一个免费账号并登录。
2. 点右上角 `+` → `New repository`。
3. Repository name 填 **`ProjectSem3_2025`**（一字不差）。
4. 选 **Public**（公开）。
5. **不要**勾选 "Add a README file"、不要加 licence、不要加 .gitignore —— 保持空仓库，这样第一次推送最干净。
6. 点 `Create repository`。页面会显示一串以 `https://github.com/你的用户名/ProjectSem3_2025.git` 开头的地址，**复制备用**。

### 第 2 步：安装 Git（如果电脑还没有）
- Windows：到 https://git-scm.com/download/win 下载安装，一路点 Next 即可。
- 装完后，在桌面项目文件夹 `ProjectSem3_2025` 上按住 Shift + 鼠标右键 → 选"在此处打开 PowerShell 窗口"（Open PowerShell window here）。
- 下面每条命令**逐条输入、回车执行**。每敲完几条就截一次图（或最后 `git log --oneline` 截一张总图）——这就是作业要的"你自己使用远程仓库的 Git 命令历史"证据。

```bash
# 进入项目文件夹（若已在文件夹里打开 PowerShell，可跳过）
cd "C:/Users/lenovo/Desktop/ProjectSem3_2025"

git init
git config user.name  "你的GitHub用户名"
git config user.email "你的注册邮箱"

git remote add origin https://github.com/你的用户名/ProjectSem3_2025.git
git branch -M main
```

### 第 3 步：分 5 次提交，让历史显示真实进度

**注意：每次只 add 当次的文件，不要一上来就 `git add .`**，否则后面几次会报 `nothing to commit`。

```bash
git add src/generate_data.py
git commit -m "Add simulated sensor data generator"

git add data/
git commit -m "Add generated sensor dataset"

git add src/pipeline.py
git commit -m "Add preprocessing, ridge regression and LSTM pipeline"

git add figures/ src/make_charts.ps1
git commit -m "Add result figures and chart generation script"

git add README.md docs/
git commit -m "Add README and bilingual setup guide"

git push -u origin main
```

> 第 `git push` 时会弹出 GitHub 登录窗口，用浏览器登录/授权即可（新版 GitHub 不再用密码，用网页授权）。
>
> **若 push 报 `rejected / non-fast-forward`**：说明建仓库时勾选了 README，远程比本地多一个文件。先执行
> `git pull origin main --allow-unrelated-histories`，再执行 `git push -u origin main` 即可。

### 第 4 步：截图留存
```bash
git log --oneline
```
把输出截图，贴到报告附录 B；或者直接截 GitHub 网页的 `Commits` 页面，同样有效。

### 第 5 步：把仓库地址填进封面
把 `https://github.com/你的用户名/ProjectSem3_2025.git` 替换封面里红色的 `[TO BE FILLED]`（GitHub URL 那一行）。

---

## 第 C 部分　演示视频（动手）

## Part C. Demo video

录一个 **10 分钟以内** 的讲解视频：展示硬件接线 → 跑一遍数据预处理/建模 → 讲解预测结果图表。传到 B 站，拿到分享链接，填进封面红色的 `Demo Video URL: [TO BE FILLED]`。

---

## 全部完成后的最后一步

拿到两个链接后，把它们发给助手，助手会立即替换封面占位并重新导出最终 PDF（无需你自己改 Word 排版）。
