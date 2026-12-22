# Android 无障碍覆盖层点击穿透（GHOSTTAP 类）机制与防护分析

> 研究/防御向文档：只讲机制、可观测特征与修复建议，不含可直接运行的攻击载荷。

## 1. 现象
覆盖层窗口（Activity 或 TYPE_APPLICATION_OVERLAY）以 NOT_TOUCHABLE 覆盖在系统无障碍设置页/确认弹窗之上，
用户在覆盖层上的点击被系统分发给下层 Settings，从而在用户不知情时完成"允许无障碍"。

## 2. 相关 AOSP 机制
- InputDispatcher 的命中测试：`InputDispatcher.cpp` `findTouchedWindowAtLocked` / `windowAcceptsTouchAt`，
  NOT_TOUCHABLE 窗口被跳过；`canWindowReceiveMotionLocked` 依据 WindowInfo.inputConfig（如 PAUSE_DISPATCHING、NOT_VISIBLE）决定是否丢弃事件。
- 遮挡判定：`windowOccludesTouchAt` + `canBeObscuredBy`；模式 `USE_OPACITY`（动画/过渡期，累计 alpha>0.8 才拦）与 `BLOCK_UNTRUSTED`（稳态一律拦）；
  可信覆盖层（TRUSTED_OVERLAY）豁免。
- 不可信触摸：`isWindowObscuredAtPointLocked` 产生 FLAG_WINDOW_IS_OBSCURED；权限弹窗按钮 `filterTouchListener`
  （AccessibilityServiceWarning.java）据此吞掉点击。
- `ActivityRecordInputSink`（Android 13+）：在 Activity surface 下加 input sink 吞掉穿透到 Activity 外的触摸；过渡期（isInTransition）自置 NOT_TOUCHABLE。
- 窗口信息通道：SurfaceFlinger→InputDispatcher `WindowInfosUpdate`（oneway，Binder 异步缓冲约 512KB）；
  `onWindowInfosChanged` 按 display 整表替换 `mWindowInfosByDisplay`；单个窗口标题过长（数十万字符）时该更新可因 ENOSPC 失败，
  窗口列表停在旧快照——旧快照不含攻击窗口时，NOT_TOUCHABLE 判定与遮挡标记都可能失效。
- `PAUSE_DISPATCHING`：InputMonitor 汇总 WindowState/ActivityRecord 状态写入 InputWindowHandle；
  `Not sending touch event ... because it is paused` 即此标志所致。

## 3. 可观测特征（检测面）
1. Settings/Accessibility 页上存在非系统 SAW 覆盖窗或 Activity 覆盖窗（dumpsys window）。
2. `enabled_accessibility_services` 在无障碍详情页/确认弹窗出现后几分钟内被写入，而无用户真实操作轨迹。
3. WindowInfosUpdate 的 stats/日志异常（窗口名单次更新失败、ENOSPC），或窗口标题超长。
4. `FLAG_WINDOW_IS_OBSCURED` 未置位但触摸命中下层：检查 InputDispatcher 窗口表与 SF 层是否一致。
5. 应用同时声明：BIND_DEVICE_ADMIN、AccessibilityService、SYSTEM_ALERT_WINDOW、NotificationListener、短信监听、REQUEST_INSTALL_PACKAGES。

## 4. 防护/修复建议（平台与应用侧）
- 关键授权页使用 `SYSTEM_FLAG_HIDE_NON_SYSTEM_OVERLAY_WINDOWS`（对 SAW 生效；Activity 覆盖窗需额外 z-order 校验）。
- 授权确认按钮对 `FLAG_WINDOW_IS_OBSCURED/PARTIALLY_OBSCURED` 一律拒绝，并在 InputDispatcher 侧校验窗口表一致性。
- 对 WindowInfosUpdate 的 ENOSPC/失败做告警，不因失败静默保留旧快照（关键窗口更新失败时降级为 BLOCK_UNTRUSTED）。
- 检查 `Settings.Secure.ACCESSIBILITY_ENABLED` 变更来源、限制可开启无障碍的包名与签名。
- 应用侧检测：禁止从无障碍设置页以外路径诱导开启；对覆盖层与无障碍自动点击做行为风控。

## 5. 参考
- AOSP：frameworks/native/services/inputflinger/dispatcher/InputDispatcher.cpp；services/core/java/com/android/server/wm/InputMonitor.java；WindowState.java、ActivityRecordInputSink.java
- GHOSTTAP artifacts：https://github.com/security-pride/GHOSTTAP-Artifacts
- Android behavior changes：Android 13/14/15 accessibility、BACKGROUND_ACTIVITY_STARTS、foreground service types