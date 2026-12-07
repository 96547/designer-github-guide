# 用阿里云 OSS 加速 GitHub Pages 上的图片

网页继续放在 GitHub Pages。只把图片复制到华东 1（杭州）的一个公共读桶，让国内打开时图片走阿里云，不再向 `github.io` 要图。

页面本身的 HTML 和脚本仍从 GitHub Pages 加载。这篇只缩短图片那一段。图片要先压过、转成 WebP，文件名用英文或拼音，做法见 [知啾：网页图片上线前先处理的三件事](2026-12-07-知啾：网页图片上线前先处理的三件事.md)。

图床单独建一个桶，权限设为公共读。存放未公开稿件的桶保持私有，不要拿来当图床。复制用的密钥只留在自己电脑上，不写进网页，也不提交到 GitHub。

## 1. 建一个杭州的公共读桶

在阿里云控制台打开对象存储 OSS，新建桶：

- 地域选华东 1（杭州）。外网地址里的地域 ID 是 `oss-cn-hangzhou`。
- 读写权限选**公共读**。不要选公共读写，那样任何人都能往桶里传文件。
- 新建桶常会默认打开「阻止公共访问」。这项开着时，公共读不生效，网页里的图片会是 403。这个图床桶要关掉它。

先不要开防盗链。防盗链的来源没写上 GitHub Pages 的地址时，图片会全部 403。

## 2. 在自己电脑上配置复制

建一个只服务于这个桶的 RAM 用户，打开编程访问，拿到 AccessKey。权限只给这个桶的列举、上传、读取和删除。这对密钥写进本机的 rclone 配置，不进项目文件夹。

安装 [rclone](https://rclone.org/downloads/) 后，执行 `rclone config`，新建一个远程，类型选 `s3`，服务商选 `Alibaba`。配置文件里对应这一段（密钥换成你自己的，桶名换成上一步的桶）：

```ini
[aliyun-images]
type = s3
provider = Alibaba
access_key_id = 你的 AccessKey ID
secret_access_key = 你的 AccessKey Secret
endpoint = https://oss-cn-hangzhou.aliyuncs.com
acl = public-read
```

`acl = public-read` 让复制上去的单个文件也能被匿名读取。漏了这一行时，桶是公共读，文件仍可能 403。

## 3. 把图片复制过去

在项目目录执行。`public/images` 换成你放图片的文件夹：

```bash
rclone copy public/images aliyun-images:你的桶名/images --progress
```

`copy` 只增补和覆盖同名文件，不删除桶里多出来的旧文件。确认网页已经改用新图之后，若要让桶和文件夹完全一致，再改用 `rclone sync`。`sync` 会删掉目标里源文件夹已经没有的文件。

复制完成后，在 OSS 控制台应能看到 `images/huixique.webp` 这样的对象。文件名与仓库里一致。

## 4. 页面改成向 OSS 要图

保留文件名，只换域名。GitHub Pages 项目站点自带的前缀（例如 `/zhijiu/`）不要写进 OSS 地址。

```text
https://你的桶名.oss-cn-hangzhou.aliyuncs.com/images/huixique.webp
```

数据文件里适合留一个统一前缀，文件名仍是 `huixique.webp`。改完后提交并推送，GitHub Pages 会更新页面；图片本身不用再推一次。

仓库里的图片可以留着当源文件。页面不要再引用 `/images/...` 这种 Pages 上的路径。

## 5. 确认国内加载走的是阿里云

用浏览器打开线上页面，在开发者工具的 Network 里筛图片请求。地址应落在 `你的桶名.oss-cn-hangzhou.aliyuncs.com`，而不是 `github.io`。

常见情况：

| 现象 | 先查 |
| --- | --- |
| 403 | 「阻止公共访问」是否还开着；文件是不是公共读；防盗链是否拦了 Pages 的域名 |
| 404 | 文件名和路径是否一致，包括大小写；中文文件名改掉没有 |
| 地址栏打开图片变成下载 | 见下一节。网页里的 `<img>` 一般仍能显示 |

把默认域名贴进地址栏时，2019 年 9 月 24 日之后新建的桶会让浏览器下载图片，而不是打开预览。这是阿里云对默认域名加的 `Content-Disposition: attachment`。网页标签里引用同一地址，图片通常仍然显示。

若页面里的图片也变成下载或无法显示，给这个桶绑定自己的域名，页面改用那个域名。桶在中国内地时，绑定的域名要先完成 ICP 备案。不备案就继续用上面的默认域名。自定义域名的绑法见阿里云文档：[通过自定义域名访问 OSS](https://help.aliyun.com/zh/oss/user-guide/access-buckets-via-custom-domain-names)。

`<img>` 引用图片不需要配置跨域。页面用脚本读取图片二进制（画到 canvas、再处理）时才需要，按上传页所在的 GitHub Pages 域名加一条 CORS，允许 `GET`。

## 6. 以后换图

本地换好图片后，再执行一次第 3 步的 `rclone copy`。同名文件会被覆盖。然后刷新线上页面，必要时在地址后加查询参数避开浏览器缓存。

费用在 OSS 控制台看账单。这种图床的开销主要是别人下载图片时的外网流出流量，存储本身只占压缩后的那一份。
