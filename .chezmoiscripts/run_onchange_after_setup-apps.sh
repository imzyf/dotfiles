#!/bin/zsh
set -euo pipefail

# Itsycal 只在启动时读这些设置，所以先退出它，写完再打开。
itsycal=com.mowglii.ItsycalApp
pkill -x Itsycal || true
while pgrep -qx Itsycal; do sleep 0.2; done

# 高亮的星期是位掩码，周日 = 1 到周六 = 64，65 是周六和周日。
defaults write $itsycal HighlightedDOWs -int 65
# 菜单栏日期用空心样式（1），0 是实心。
defaults write $itsycal MenuBarIconType -int 1
# 日程弹窗的选项序号：0 到 7 是对应天数，8 是 14 天，9 是 31 天。
defaults write $itsycal ShowEventDays -int 7
# 菜单栏图标旁显示带秒的 24 小时制时间。
defaults write $itsycal ClockFormat -string HH:mm:ss
defaults write $itsycal ShowMonthInIcon -bool true
# 尺寸由偏好设置里的滑块写入，所以是浮点数：0 小，1 中，2 大。
defaults write $itsycal SizePreference -float 1
# 主题：0 跟随系统，1 浅色，2 深色。
defaults write $itsycal ThemePreference -int 2

open -b $itsycal
