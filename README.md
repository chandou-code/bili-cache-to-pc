# B站缓存视频下载工具

从手机B站缓存自动下载视频到电脑，支持音视频合并、多分P处理、自动跳过已下载。

## 功能特点

- ✅ 自动扫描手机B站缓存目录
- ✅ 支持多分P视频自动合并
- ✅ 音视频流自动合并为MP4
- ✅ 按视频标题和分P命名文件
- ✅ 自动清理中间文件
- ✅ 智能跳过已下载视频

## 前置要求

1. **ADB** - Android Debug Bridge
   - 用于连接手机
   - 下载：https://developer.android.com/studio/command-line/adb

2. **FFmpeg** - 音视频处理工具
   - 用于合并音视频流
   - 下载：https://ffmpeg.org/download.html

3. **Python 3.x**

## 使用方法

### 1. 手机设置
- 开启开发者模式
- 开启 USB 调试
- 用 USB 连接电脑并授权

### 2. 安装依赖
```bash
pip install pywin32  # Windows 用户
```

### 3. 运行脚本
```bash
python bili_cache_processor.py
```

### 4. 查看结果
视频将保存在 `B站缓存` 文件夹中

## 工作原理

B站手机缓存采用音画分离存储：
- `video.m4s` - 视频流
- `audio.m4s` - 音频流
- `entry.json` - 视频信息

本工具自动：
1. 扫描手机缓存目录
2. 读取视频信息
3. 下载音视频流
4. 使用 FFmpeg 合并为 MP4
5. 按标题命名并清理中间文件

## 目录结构

```
B站缓存/
├── 视频标题1/
│   ├── P01_分P标题.mp4
│   ├── P02_分P标题.mp4
│   └── ...
├── 视频标题2/
│   └── P01_视频标题.mp4
└── ...
```

## 注意事项

- 确保手机已开启 USB 调试
- 确保电脑已安装 ADB 和 FFmpeg
- 首次运行会下载所有缓存，后续运行只下载新增内容

## License

MIT