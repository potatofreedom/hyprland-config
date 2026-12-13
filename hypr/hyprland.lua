-- ╔══════════════════════════════════════════╗
-- ║       HYPRLAND CONFIGURATION             ║
-- ║   Maibenben X525 | i5-12400 | RTX 4060   ║
-- ╚══════════════════════════════════════════╝
--
-- Всё лежит в conf/. Каждый require() Hyprland изолирует: ошибка в одном
-- файле не роняет остальные. Клавиши идут первыми, чтобы рабочий стол
-- оставался управляемым, что бы ни сломалось ниже.

require("conf.binds")
require("conf.env")
require("conf.monitors")
require("conf.input")
require("conf.behavior")
require("conf.look")
require("conf.animations")
require("conf.rules")
require("conf.autostart")
