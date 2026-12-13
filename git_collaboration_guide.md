# 团队 Git 代码共享与协作快速上手指南

> **适用对象**：项目组全体成员（成员 A、B、C、D）  
> **核心目标**：实现 Python 清洗脚本、Vue 前端代码与静态 JSON 数据的顺畅共享，做到**零文件覆盖、零大文件卡死、极少代码冲突**。

---

## ⚠️ 开工前必读：三条铁律（防炸库）

1. **严禁上传原始大文件！**  
   OULAD 原始数据集（尤其是 `studentVle.csv`）体积高达数百 MB，超过 GitHub/Gitee 单文件 100MB 限制，一旦提交会导致整个仓库卡死无法推送。  
   👉 **约定**：`data_raw/`（原始 CSV）和 `data_interim/`（中间清洗表）统一通过**微信群/QQ群/网盘**共享，**绝对不进 Git**！Git 只存代码和轻量级 `public/data/*.json`。
2. **严禁直接往 `main` 分支推送代码！**  
   `main` 是全组随时可演示的稳定主干。每人只在自己的专属分支开发，功能写完后通过网页端提交合并请求（PR/MR）。
3. **开工先拉取（Pull），下班前推送（Push）**  
   每天写代码前先同步一次主干最新进度，避免和队友的版本脱节。

---

## 一、 首次环境配置（每人只需做 1 次）

### 1. 安装 Git 并绑定身份
下载安装 [Git](https://git-scm.com/downloads)（一路默认下一步即可），安装完成后打开终端（Windows 推荐右键打开 `Git Bash` 或直接使用 VS Code 终端），输入以下命令设置你的名字和邮箱（**替换为你自己的信息**）：

```bash
git config --global user.name "你的名字或拼音"
git config --global user.email "你的邮箱@example.com"
```

### 2. 克隆（下载）项目仓库到本地
项目仓库已由成员 A 在 GitHub 初始化完成（仓库地址：[lk1034239216-source/oulad-dashboard](https://github.com/lk1034239216-source/oulad-dashboard)）。组内其他成员（B、C、D）在本地打开终端执行以下命令拉取代码（国内网络访问 GitHub 如遇超时，请先开启本地代理或镜像加速）：

```bash
# 克隆小组实际 GitHub 仓库到本地
git clone https://github.com/lk1034239216-source/oulad-dashboard.git

# 进入项目文件夹
cd oulad-dashboard
```

> **提示**：克隆完成后，请按第二节与第三节切换至你自己的专属分支（如 `git checkout -b feat/member-b-sankey`），并将群共享中的 `data_raw/`（原始 OULAD CSV 数据集）手动复制到项目根目录下（已被 `.gitignore` 自动忽略，不会误传）。

### 3. 【已完成】配置 `.gitignore` 文件
项目根目录的 `.gitignore` 已由成员 A 初始化并提交至 `main` 分支，**其他队友克隆仓库后可直接使用，无需重复创建**。当前规则会自动屏蔽大文件、开题资料和本地临时文件，防止队友手滑误传：

```gitignore
# ====== 1. 严禁上传的大体量数据目录 ======
data_raw/
data_interim/
开题报告/
*.csv
*.parquet
*.zip

# ====== 2. 前端依赖与打包产物 ======
node_modules/
dist/
.vite/

# ====== 3. Python 缓存与虚拟环境 ======
__pycache__/
*.py[cod]
.venv/
venv/
.ipynb_checkpoints/

# ====== 4. 系统与编辑器临时文件 ======
.DS_Store
Thumbs.db
.vscode/
.idea/
```

---

## 二、 团队分支与“地盘”划分（物理隔离防冲突）

全组采用**一人一分支**模式。大家只修改自己“地盘”内的文件，就能从根源上避免 90% 的代码冲突：

| 成员 | 专属分支名 | 负责修改的脚本与数据文件 | 负责修改的前端组件目录 |
| :--- | :--- | :--- | :--- |
| **成员 A** | `feat/member-a-trend` | `scripts/00_clean_base.py`<br>`scripts/01_gen_overview_trend.py`<br>`public/data/courses.json`<br>`public/data/*/overview_trend.json` | `TopHeader.vue`、`KpiCards.vue`<br>`WeeklyTrendChart.vue`、`WeekTimeline.vue` |
| **成员 B** | `feat/member-b-sankey` | `scripts/02_gen_assessment_resource.py`<br>`public/data/*/assessment_resource.json` | 3-4-3 布局框架、`stores/dashboard.js`<br>`AssessmentSankey.vue`、`ResourceCompareChart.vue` |
| **成员 C** | `feat/member-c-scatter` | `scripts/03_gen_behavior_scatter.py`<br>`public/data/*/behavior_scatter.json` | `assets/echarts-theme.json`<br>`BehaviorScatter.vue` |
| **成员 D** | `feat/member-d-risk` | `scripts/04_gen_risk_profile.py`<br>`public/data/*/risk_profile.json` | `RiskAlertTable.vue`、`StudentRadar.vue` |

---

## 三、 每日开发标准 5 步法（背下来就行）

以下以 **成员 C** 为例（其他成员请把 `feat/member-c-scatter` 换成自己的分支名）：

### 第 1 步：切换到自己的专属分支
```bash
# 【仅第一次】从 main 创建并切换到自己的分支
git checkout -b feat/member-c-scatter

# 【以后每天】直接切换分支（不要再加 -b）
git checkout feat/member-c-scatter
```

### 第 2 步：拉取主干最新代码（防脱节）
写代码前，先看看队友有没有往 `main` 合并了新框架或新配色：
```bash
git pull origin main
```

### 第 3 步：安心写代码，并检查改动了哪些文件
写完一段功能后，查看当前状态，**重点检查有没有误把大文件加进来**：
```bash
git status
```

### 第 4 步：暂存并提交代码（写清你干了啥）
```bash
# 将所有改动加入暂存区
git add .

# 提交到本地仓库（-m 后面写清楚本次改了什么）
git commit -m "feat(C): 完成四象限散点图基础渲染与均值参考线"
```
> **提交信息前缀建议**：`feat:`（新功能）、`fix:`（修 Bug）、`data:`（更新 JSON 数据）、`style:`（调样式配色）、`docs:`（改文档）。

### 第 5 步：推送到远程仓库（共享给队友）
```bash
git push origin feat/member-c-scatter
```

---

## 四、 如何把大家的代码合流到 `main`（合流联调）

当你完成了一个完整阶段（例如：写完了自己的 Python 脚本并生成了 JSON，或画完了 ECharts 图表），按以下步骤申请合并：

1. 在本地执行完上面的第 4、5 步，把最新代码 `push` 到你的远程分支。
2. 打开浏览器进入小组的 GitHub 仓库主页：[https://github.com/lk1034239216-source/oulad-dashboard](https://github.com/lk1034239216-source/oulad-dashboard)。
3. 点击页面上的 **Pull Requests** $\to$ 点击 **New Pull Request**。
4. 设置合并方向：`base: main` $\leftarrow$ `compare: feat/你的分支名`。
5. 填写简短标题（如“合并成员C散点图组件”），点击提交。
6. 在微信群里 `@组长` 或 `@成员B` 确认无冲突后，点击 **Merge** 按钮即合流成功！合流后，其他队友执行 `git pull origin main` 就能立刻拿到你的最新代码。

---

## 五、 新手高频踩坑与救命指南

### ❓ 情况 1：刚 `git pull` 就报错提示 `CONFLICT (冲突)` 怎么办？
**不要慌，千万别直接删文件夹重下！**  
直接用 **VS Code** 打开冲突的文件，VS Code 会用醒目的颜色标出两段代码：
* `Accept Current Change`（保留你本地写的）
* `Accept Incoming Change`（采用队友刚合并的）
* `Accept Both Changes`（两段都要）

直接用鼠标点选正确的一段，保存文件，然后重新执行 `git add .` $\to$ `git commit -m "fix: 解决合并冲突"` 即可。

### ❓ 情况 2：不小心把某个几十 MB 的 CSV `commit` 了，导致 `push` 失败怎么办？
如果你只是刚 `commit` 还没 `push` 成功，用下面命令撤销最近一次提交（**代码改动会完整保留，不会丢失**）：
```bash
git reset --soft HEAD~1
```
然后把大文件移出仓库或写入 `.gitignore`，重新 `add`、`commit`、`push`。

### ❓ 情况 3：文件改乱了（还没 `commit`），想一键还原到上次提交的状态？
```bash
# 还原单个改坏的文件
git checkout -- 报错的文件路径

# 例如：git checkout -- scripts/00_clean_base.py
```

### ❓ 情况 4：推荐用图形化工具偷懒吗？
**完全推荐！** 如果记不住命令，可以直接使用 **VS Code 左侧栏第三个图标（源代码管理）**：
* 点文件旁的 `+` 号 = `git add`
* 顶部输入框写说明并点蓝色“提交”按钮 = `git commit`
* 点“同步更改 / 推送”按钮 = `git push`
但**分支切换**和**拉取 `main`** 仍建议牢记上述基本概念，避免提交错分支。

---

## 六、 极简命令速查表（建议收藏）

| 场景 | 命令 |
| :--- | :--- |
| 下载仓库到本地 | `git clone https://github.com/lk1034239216-source/oulad-dashboard.git` |
| 查看当前在哪个分支 | `git branch` |
| 创建并切换新分支 | `git checkout -b <分支名>` |
| 切换到已有分支 | `git checkout <分支名>` |
| 同步主干最新代码 | `git pull origin main` |
| 查看当前文件修改状态 | `git status` |
| 暂存并提交全部改动 | `git add .` 然后 `git commit -m "说明"` |
| 推送到自己的远程分支 | `git push origin <你的分支名>` |