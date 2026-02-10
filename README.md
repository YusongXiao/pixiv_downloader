# Pixiv Image Downloader

一个简单易用的 Python 脚本，用于下载 Pixiv 原图。支持普通作品及 R-18/限制级作品。

## 准备工作

确保你已经安装了 Python 3 和 `requests` 库：

```bash
pip install requests
```

## 快速开始

### 1. 下载普通作品
直接运行脚本并附带 Pixiv 作品链接即可：

```bash
python pixiv_downloader.py https://www.pixiv.net/en/artworks/xxx
```
图片将自动保存到 `downloads` 文件夹中。

### 2. 下载 R-18 / 限制级作品
下载需要登录才能查看的作品（如 R-18），需要提供你的 Pixiv 登录 Cookie (`PHPSESSID`)。

**步骤：**
1. 在浏览器中登录 Pixiv。
2. 按 `F12` 打开开发者工具，进入 **Application** (应用) -> **Cookies** -> `https://www.pixiv.net`。
3. 找到名为 `PHPSESSID` 的 Cookie，复制它的值（Value）。
4. 运行脚本时加上 `--cookie` 参数：

```bash
python pixiv_downloader.py https://www.pixiv.net/en/artworks/xxx --cookie "PHPSESSID=你的Cookie值"
```

> **注意**：Cookie 包含你的登录失效，请不要将其分享给他人。如果脚本提示失效，请重新获取最新的 Cookie。

### 3. 下载 Ugoira (动图/视频)
对于 Pixiv 上的动图（Ugoira），脚本会自动下载动画 ZIP 包，并将其转换为 **MP4 视频**。

**要求：**
- 需要系统中安装 [FFmpeg](https://ffmpeg.org/download.html) 并添加到环境变量 PATH 中。
- 如果未安装 FFmpeg，脚本只会下载动画原始 ZIP 文件和帧时间 JSON 数据，不会生成视频。

**命令：**
和其他作品一样直接输入链接即可：
```bash
python pixiv_downloader.py https://www.pixiv.net/en/artworks/xxx ...
```
脚本会自动检测到这是动图，并开始转换处理。

## 4. 批量下载 & Cookie 轮询

### 批量下载 (list.txt)
在脚本同目录下创建 `list.txt` 文件，将需要下载的作品链接或 ID 逐行写入：
```text
11223344
https://www.pixiv.net/artworks/xxx
99887766
```
直接运行脚本（不带 URL 参数）即可自动下载列表中的所有作品：
```bash
python pixiv_downloader.py
```

### Cookie 轮询 (cookie.txt)
为防止单账号高频请求被限制，支持使用多个 Cookie 轮询下载。
在脚本同目录下创建 `cookie.txt` 文件，将 PHPSESSID 值逐行写入：
```text
你的第一个Cookie值
你的第二个Cookie值
```
运行脚本时（不带 `--cookie` 参数）会自动读取并轮询使用这些 Cookie。

