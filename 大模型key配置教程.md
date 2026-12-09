# 配置大模型 key（LLM_API_KEY）图文教程

兴趣雷达不填大模型 key 也能用，但那时是**规则打分**：只有和你口味里的类型、作者、系列直接对上的才会推，理由也是固定模板，很多天会是空的。

填上大模型 key 以后，大模型会读你“喜欢它哪一点”，从当天全部候选里挑，并写出具体的推荐理由，比如“和你喜欢的《饮食男女》一样，写一家人饭桌上的心事”。

key 要用你**自己的账号**申请，费用记在你自己的账上。每天跑一次，DeepSeek 大约一个月几块钱。

**有两种用法，按需要选：**

| | A. 在网页上填 | B. 填进仓库 Secrets |
|---|---|---|
| 适合 | 只是想试试；没有 Fork 仓库 | Fork 了一份自己用 |
| 效果 | 你点一次按钮，挑一次 | 每天早上自动用大模型挑好 |
| key 存在哪 | 你自己的浏览器里 | 你仓库的加密 Secrets 里，谁也看不到 |
| 要多久 | 1 分钟 | 3 分钟 |

两种都要先申请一个 key：先看[第一步](#第一步申请一个大模型-key)，再看 [A](#a在网页上填) 或 [B](#b填进仓库-secrets每天自动用)。

---

## 第一步：申请一个大模型 key

推荐 **DeepSeek**：便宜，中文好，国内能直接打开。用别家也可以，见本节最后的表。

1. 打开 https://platform.deepseek.com/ ，用手机号收验证码登录（没注册过的会自动注册）。

   ![DeepSeek 开放平台登录页：① 填手机号收验证码 ② 登录](guide/llm-key/08-deepseek-login.png)

2. 登录后点左侧的 **充值**，先充几块钱。没有余额的 key 调用会失败。
3. 点左侧的 **API keys** → **创建 API key**，名字随便填（比如 `interest-radar`）。
4. 弹窗里会显示一串以 `sk-` 开头的字符，**立刻复制保存**。它只显示这一次，关掉就看不到了；丢了只能删掉重新创建。

> key 就是密码。不要发给别人，不要贴到 issue、聊天群里，也**不要写进 `taste.yaml` 或任何仓库文件**：仓库是公开的，写进去所有人都能看到。

**用别家也可以**（都兼容 OpenAI 接口格式）：

| 服务商 | 在哪申请 key | 接口地址（`LLM_BASE_URL`） | 模型（`LLM_MODEL`，以各家文档为准） |
|---|---|---|---|
| DeepSeek | https://platform.deepseek.com/api_keys | 不用填（默认就是） | 不用填（默认 `deepseek-chat`） |
| Kimi（月之暗面） | https://platform.moonshot.cn/console/api-keys | `https://api.moonshot.cn/v1` | `moonshot-v1-8k` |
| 通义千问（阿里云百炼） | https://bailian.console.aliyun.com/ → API-KEY | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| 硅基流动 | https://cloud.siliconflow.cn/account/ak | `https://api.siliconflow.cn/v1` | `deepseek-ai/DeepSeek-V3` |
| OpenAI | https://platform.openai.com/api-keys | `https://api.openai.com/v1` | `gpt-4o-mini` |

---

## A：在网页上填

1. 打开简报页（别人的也行，比如 https://ziheng-work.github.io/interest-radar/ ）。
2. 点 **设置 key** 展开，选服务商，把 key 粘贴进 **API key**。接口地址和模型会按服务商自动填好，一般不用改。
3. 点 **用我的大模型 key 重新挑**，等十几秒。

![网页上的“设置 key”：① 选服务商 ② 粘贴 key ③ 点“用我的大模型 key 重新挑”](guide/llm-key/09-page-key.png)

- key 只存在你这个浏览器里，从你的浏览器直接发给你选的服务商，不经过兴趣雷达的任何服务器。用公用电脑时，取消勾选“记住在这个浏览器”。
- 打分用的口味：你在“设置口味”页填过就用你的，没填过就用这个页面主人的。
- 智谱等不允许网页直接调用的服务商，这里用不了，可以用 B。

---

## B：填进仓库 Secrets（每天自动用）

前提：你已经按[使用指南](使用指南.md)第 1 步 Fork 了一份。下面的操作都在**你自己的** `interest-radar` 仓库里做（地址是 `github.com/你的用户名/interest-radar`）。

### 1. 打开仓库设置

点仓库顶部的 **Settings**（①）。

![仓库顶部的 Settings 标签](guide/llm-key/01-settings.png)

> 看不到 Settings？说明你打开的是别人的仓库，或者窗口太窄被收进了右边的 `···` 菜单里。

### 2. 找到 Secrets and variables → Actions

左侧菜单往下翻，点 **Secrets and variables**（②）展开，再点下面的 **Actions**（③）。

![左侧菜单：② Secrets and variables ③ Actions](guide/llm-key/02-secrets-menu.png)

### 3. 新建一个 Secret

确认上方选的是 **Secrets** 标签（④），在 **Repository secrets** 下面点绿色的 **New repository secret**（⑤）。

![④ Secrets 标签 ⑤ New repository secret 按钮](guide/llm-key/03-new-secret.png)

> 注意是 **Repository secrets**，不是上面的 Environment secrets。

### 4. 填名字和 key，保存

- **Name**（⑥）：填 `LLM_API_KEY`，一字不差，全部大写，中间是下划线。
- **Secret**（⑦）：粘贴第一步复制的 key（`sk-` 开头那串），前后不要有空格或换行。
- 点 **Add secret**（⑧）。

![⑥ Name 填 LLM_API_KEY ⑦ Secret 粘贴 key ⑧ Add secret](guide/llm-key/04-fill-secret.png)

保存后，列表里会出现 `LLM_API_KEY`。之后谁也看不到它的值（包括你自己），只能更新或删除。key 换了的话，点它右边的铅笔图标改。

### 5. 用的不是 DeepSeek？再加两个变量

用 DeepSeek 的**跳过这一步**。

用别家的，回到第 3 步那个页面，切到 **Variables** 标签 → **New repository variable**，加两个变量（值见[第一步](#第一步申请一个大模型-key)的表）：

- `LLM_BASE_URL`：接口地址，比如 Kimi 填 `https://api.moonshot.cn/v1`
- `LLM_MODEL`：模型名，比如 Kimi 填 `moonshot-v1-8k`

![① Name 填 LLM_BASE_URL ② Value 填接口地址 ③ Add variable](guide/llm-key/05-variables.png)

> 只有这两个放 **Variables**。key 一定要放 **Secrets**：Variables 是明文，别人能看到。

### 6. 手动跑一次

不想等到明天早上，可以马上跑一次：顶部 **Actions**（①）→ 左侧 **每日简报**（②）→ 右边 **Run workflow**（③）→ 弹出框里再点绿色的 **Run workflow**（④）。

![① Actions ② 每日简报 ③④ Run workflow](guide/llm-key/06-run-workflow.png)

### 7. 确认用上了大模型

等 2 分钟左右，列表最上面那次运行变成绿色的 ✓ 以后，点进去 → 左侧点 **radar** → 展开 **生成今天的简报**（①）。看每一类最后括号里的字（②）：

- `（llm）`：用上大模型了，配置成功 🎉
- `（rule）`：还是规则打分，key 没生效，看下面的常见问题。

![① 展开“生成今天的简报” ② 括号里是 llm 还是 rule](guide/llm-key/07-check-log.png)

> 上图是还没配 key 时的样子，所以显示的是 `（rule）`。

然后打开你的简报网址，就能看到大模型挑的推荐和理由了。

---

## 常见问题

**日志里还是 `（rule）`**
- 往上翻日志，找 `[LLM] ... 调用失败，改用规则打分：...` 这一行，后面就是原因：
  - `HTTP Error 401`：key 填错了，或者多复制了空格。到 Secrets 里点 `LLM_API_KEY` 的铅笔图标重新粘贴。
  - `HTTP Error 402`：余额不足，去服务商那里充值。
  - `HTTP Error 404`：模型名或接口地址不对，检查第 5 步的两个变量。
- 没有这一行：说明根本没读到 key。检查 Secret 名字是不是一字不差的 `LLM_API_KEY`，有没有放成 Environment secrets 或 Variables。
- 某一类候选是 0 条时，不会调大模型，那一类也会显示 `（rule）`，这是正常的。

**会花多少钱？**
每天每类调用一次，一次几千个字。DeepSeek 一个月大约几块钱，其他家各有价格。可以在服务商后台设置用量上限。

**别人 Fork 我的仓库，能用我的 key 吗？**
不能。Secrets 不会跟着 Fork 走，别人 Fork 后要填自己的。

**不想用了怎么办？**
到 Secrets 里删掉 `LLM_API_KEY`，雷达会自动回到规则打分。也可以去服务商后台把这个 key 删掉。
