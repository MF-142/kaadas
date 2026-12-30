# 凯迪仕门锁 Home Assistant 集成

凯迪仕智能门锁的 Home Assistant 自定义集成，支持**自动登录（免抓包、免手动配置）**和手动连接参数登录，并提供门锁事件、异常预警、门铃访客、设备信息及家庭成员开门反馈。

当前版本：**1.3.8**

## 安装

### HACS（推荐）

1. HACS → 右上角 ⋮ → 自定义 repositories（Custom repositories）。
2. 仓库地址填 `https://github.com/MF-142/kaadas`，类别选择 **Integration**。
3. 安装「Kaadas Lock」后重启 Home Assistant。
4. 在「设置 → 设备与服务 → 添加集成」中搜索「凯迪仕门锁」。

### 手动安装

1. 备份 Home Assistant 中现有的 `custom_components/kaadas` 目录。
2. 将本仓库的 `custom_components/kaadas` 复制到 Home Assistant 的 `/config/custom_components/`。
3. 确认目录结构为 `/config/custom_components/kaadas/manifest.json`。
4. 重启 Home Assistant 后添加集成。

从旧版本升级时，建议先备份配置并保留原有配置条目；通常不需要删除设备或重新创建集成。旧的手动配置条目可以继续使用，也可以在「选项 → 连接与显示名称」里改用自动登录重新获取凭证。

## 登录方式

- **自动登录（免手动配置）**：只需输入凯迪仕智能 App 的账号和密码，集成自动完成认证、获取访问令牌（Token）、用户 UID 和绑定门锁列表，选择门锁即可接入。若服务器要求图形验证码，按界面提示查看图片并输入即可。**密码仅用于本次登录过程，不会作为配置项保存。**
- **手动登录**：沿用原 V1.2.2 方式，填写本人当前 App 会话中取得的访问令牌、用户 UID、门锁序列号及必要连接参数。

登录成功后，访问令牌、用户 UID 和门锁序列号会作为运行所需配置保存在 Home Assistant 配置条目中。这些值属于个人账户/设备凭证，不要将 Home Assistant 的配置备份、`.storage` 目录或真实诊断数据公开分享。

### 重新认证

当访问凭证失效时，Home Assistant 会弹出重新认证提示，输入凯迪仕智能 App 账号与密码即可刷新 Token 与 UID。重新认证**只更新凭证**，不会更换已绑定的门锁，也不会改动成员配置、显示名称与轮询设置；无需删除集成重建。

## 提供哪些实体

| 平台 | 实体 | 说明 |
|---|---|---|
| 锁 | 门锁（只读） | `locked` / `unlocked` / `unknown`，由开锁记录推导；远程上锁/开锁暂不支持 |
| 二元传感器 | 门锁总体状态 | `lock` 设备类：`on` = 已开锁，`off` = 已锁定；属性含最近一次开锁来源/方向 |
| 二元传感器 | `<成员> 开门反馈` | 每位启用反馈的成员各一个；仅表示一次开门动作，**不代表在家或离家** |
| 传感器 | 上次开锁方式 | 最近一条开锁记录文本、时间、密码编号与接口昵称 |
| 传感器 | 预警信息 | 最近一条异常预警文本；无预警时显示「无预警信息」 |
| 传感器 | 门铃记录 | 最近一条门铃访客记录 |
| 传感器 | 电量 / WiFi名称 / 开锁计数 / 门锁名称 / 管理员 | 来自绑定设备信息，按「轮询与预警通知」中的设备信息间隔刷新 |
| 图像 | 访客抓拍 | 自动旋转 90° 并缓存，同时写入 `/config/www/kaadas/doorbell_latest.jpg` |

## 事件与自动化

集成在事件总线上触发以下事件，可用于自动化；即使关闭内置 HA 通知，事件仍会发出。

- `kaadas_alarm`：出现新的异常预警时触发。数据含 `text_content`、`text_title`、`warning_type`、`time`、`create_time`、`timestamp`、`entry_id`。
- `kaadas_member_return`：匹配到已配置成员开门时触发。数据含 `member_id`、`member_name`、`time`、`text_content`、`direction`（`entry`）、`entry_id`。

```yaml
automation:
  - alias: "凯迪仕预警推送到手机"
    trigger:
      - platform: event
        event_type: kaadas_alarm
    action:
      - service: notify.mobile_app_your_phone
        data:
          title: "凯迪仕预警信息"
          message: "{{ trigger.event.data.text_content }}"

  - alias: "记录家庭成员开门"
    trigger:
      - platform: event
        event_type: kaadas_member_return
    action:
      - service: logbook.log
        data:
          name: "{{ trigger.event.data.member_name }}"
          message: "开门：{{ trigger.event.data.text_content }}"
```

## WebSocket 实时加速（小程序凭证可选）

小程序通道**完全可选**，不影响 App 登录与门锁主流程：

| 配置情况 | 行为 |
|---|---|
| 不填写小程序凭证（默认） | 仅使用 App 登录 + 定时轮询，不发起小程序 WS 连接，也不会产生 403 告警 |
| 填写小程序 Token 并勾选启用 | 连接 `wss://miniws-cn.kaadas.com/ws/api/`，收到推送立即刷新协调器，心跳 10 秒、断线自动退避重连 |
| 填写 openId + 手机号（可选 openIdToken） | 通过小程序 `/user/login` 自动换取 Token，并在握手被拒时尝试自动续期 |

配置入口：「设置 → 设备与服务 → 凯迪仕门锁 → 配置 → 小程序实时通道（可选）」，**所有字段均可留空**。App 端 Token 与小程序的 WS 通道不通用，务必使用小程序凭证；校验失败时仅告警一次并降频重试，**轮询始终保留**，门锁功能不受影响。小程序凭证失效不会触发 App 重新认证。

## 家庭成员管理

通过集成选项中的「成员管理」进入独立的横向成员管理页面（也可直接访问 `/kaadas-members`）。管理员可添加、编辑、启用/停用或删除成员，并设置接口昵称匹配方式及 HA 通知。成员修改需在横向表格中点击保存后生效。

## 安全与隐私

- 源码不包含任何用户的 App 账号、密码、访问令牌、用户 UID、门锁序列号、家庭成员清单或会话凭证。
- 普通诊断信息仅保留必要的运行阶段、HTTP/业务状态及耗时，不输出账号、密码、访问令牌、会话凭证、请求内容或内部接口地址。
- 自动登录使用通用客户端参数，不预置具体手机型号、系统版本或网络栈标识；必要请求字段仍会按程序要求发送。
- 手动连接模式要求使用者自行填写当前会话所需的连接参数。请勿将真实参数、配置备份、日志原文或抓取文件公开分享。
- 门铃抓拍属性中的 `thumb_url` 可能包含图片签名，实体属性与状态同样不建议公开传播。

## 商标说明

`Kaadas` / `凯迪仕` 及相关标识版权归凯迪仕所有。本仓库 `brand/` 中的图标取自[凯迪仕官网](https://www.kaadas.com/)公开素材（`/images/logo.png` 与 `/favicon.ico`），仅用于指明本集成所接入的服务，不代表获得授权或背书。

## 许可证

本项目采用 [AGPL-3.0-only](LICENSE) 开源协议（GNU Affero General Public License v3.0，仅此版本）。所有源码文件均带 `SPDX-License-Identifier: AGPL-3.0-only` 头，版权与第三方来源、商标声明见 [NOTICE](NOTICE)。

AGPL 要求：若你修改本项目并通过网络向用户提供（包括以 Home Assistant 集成形式运行），需要向使用者提供对应修改版本的完整源代码。上游自动登录实现已不可公开访问、原许可未核实，相关声明亦记录在 `NOTICE` 中。

## 版本记录

- **1.4.2**：改用 `async_get_device_by_identifier` 按 config entry 精确查找设备，清除 HA 2027.8 将移除 `async_get_device` 的弃用警告；旧版 HA 自动回退原有查找方式。
- **1.4.1**：小程序凭证改为完全可选（独立配置步骤），未配置时不启动 WS、不产生 403 告警；支持直接填小程序 Token 或用 openId + 手机号自动换取/续期；小程序凭证失效不再误触发 App 重新认证。
- **1.4.0**：新增云端 WebSocket 实时加速（失败自动回落轮询，可在选项中关闭，401 触发重新认证）；新增只读 `lock` 实体。
- **1.3.8**：改进自动登录失败诊断（`invalid_auth` 文案引导查看业务码，日志仅记录业务码与账号格式）；补齐英文错误文案；新增认证客户端纯函数单元测试。
- **1.3.7**：补充 AGPL-3.0-only 许可证全文、SPDX 头与 NOTICE（上游来源及商标归属声明）。
- **1.3.6**：品牌图标改用凯迪仕官网官方 K 标与字标，重新生成 256×256 / 512×512 透明图标及明暗横版 logo，并补充商标归属说明。
- **1.3.5**：门铃图像实体改用 HA 共享会话与配置目录、图像旋转移出事件循环、统一 JPEG 编码并脱敏日志；补齐 `Pillow` 依赖；新增凭证失效重新认证流程；重做符合 HA 规范的品牌图标；补齐英文翻译缺失描述；修正冷启动基线与设备匹配提示。
- **1.3.4**：新增 App 账号密码自动登录、图形验证码、绑定门锁选择、家庭成员横向管理页面。

## 特别感谢

- 自动登录能力来自 [chexiansheng/kaadas](https://github.com/chexiansheng/kaadas) 的 V1.3.4 实现，本仓库在其基础上保持 HACS 标准目录结构同步更新。
- 由 hassbian 的 @starxxxw 提供的思路。
- 抓包思路来源：[流程系列] 凯迪仕门锁通过APP抓包方式接入HA https://bbs.hassbian.com/thread-24121-1-1.html
- WebSocket 实时加速的功能设计参考了 [shawjiniu/kaadas-ha](https://github.com/shawjiniu/kaadas-ha) 的公开说明；对应代码为本仓库独立实现，未复制该仓库源码（详见 `NOTICE`）。
