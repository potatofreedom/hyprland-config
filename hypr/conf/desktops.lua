-- Один рабочий стол на все экраны.
--
-- У Hyprland стол всегда принадлежит одному экрану. Поэтому «стол 3» здесь —
-- это 3 на главном экране и 13 на втором (на третьем был бы 23), и
-- переключаются они вместе, чем бы ни переключали: клавишами, свайпом,
-- колесом или щелчком в панели.
--
-- Главный экран — встроенный, если он есть. С одним экраном всё как обычно.

local D = {}
local PER_SCREEN = 10   -- столов на экран
local PINNED = 5        -- столько иероглифов в панели видно всегда

local rules = {}        -- номер стола -> { monitor, handle }
local home = {}         -- окна, переехавшие с отключённого экрана: адрес -> его номер

local function screens()
    local list = {}
    for _, m in ipairs(hl.get_monitors()) do
        if m.enabled ~= false and not m.is_mirror and m.name ~= "FALLBACK" then
            list[#list + 1] = m
        end
    end
    local function builtin(m) return m.name:match("^eDP") ~= nil or m.name:match("^LVDS") ~= nil end
    table.sort(list, function(a, b)
        if builtin(a) ~= builtin(b) then return builtin(a) end
        return a.id < b.id
    end)
    return list
end

local function desktop(id) return (id - 1) % PER_SCREEN + 1 end
local function screen_of(id) return (id - 1) // PER_SCREEN + 1 end
local function id_on(screen, n) return (screen - 1) * PER_SCREEN + n end

-- на каком экране и столе сейчас фокус
local function here()
    local active = hl.get_active_monitor()
    for i, m in ipairs(screens()) do
        if active and m.name == active.name then
            local ws = m.active_workspace
            return i, ws and ws.id > 0 and desktop(ws.id) or 1
        end
    end
    return 1, 1
end

-- остальные экраны показывают тот же стол
local function follow(n, except)
    for i, m in ipairs(screens()) do
        local ws = m.active_workspace
        if m.name ~= except and not (ws and ws.id == id_on(i, n)) then
            m:set_workspace(id_on(i, n))
        end
    end
end

-- ===== Для клавиш и панели =====
function D.go(n)
    hl.dispatch(hl.dsp.focus({ workspace = id_on((here()), n) }))
end

function D.send(n)
    hl.dispatch(hl.dsp.window.move({ workspace = id_on((here()), n) }))
end

-- следующий / предыдущий стол, на котором что-то открыто
function D.step(by)
    local _, now = here()
    local busy = {}
    for _, ws in ipairs(hl.get_workspaces()) do
        if ws.id > 0 and ws.windows > 0 then busy[desktop(ws.id)] = true end
    end
    for i = 1, PER_SCREEN - 1 do
        local n = (now - 1 + by * i) % PER_SCREEN + 1
        if busy[n] then return D.go(n) end
    end
end

-- ===== Экраны подключили или отключили =====
local function bind_rules(list)
    for id, r in pairs(rules) do
        local m = list[screen_of(id)]
        if not m or m.name ~= r.monitor then
            r.handle:set_enabled(false)
            rules[id] = nil
        end
    end
    for i, m in ipairs(list) do
        for n = 1, PER_SCREEN do
            local id = id_on(i, n)
            if not rules[id] then
                rules[id] = { monitor = m.name, handle = hl.workspace_rule({
                    workspace = tostring(id), monitor = m.name,
                    persistent = n <= PINNED, default = n == 1,
                }) }
            end
        end
    end
end

local function arrange()
    local list = screens()
    if #list == 0 then return end
    local _, now = here()
    bind_rules(list)

    for _, w in ipairs(hl.get_windows()) do
        local id = w.workspace and w.workspace.id or 0
        if id > 0 then
            local to
            if screen_of(id) > #list then
                home[w.address] = screen_of(id)     -- его экрана больше нет: на главный
                to = id_on(1, desktop(id))
            elseif home[w.address] and list[home[w.address]] then
                to = id_on(home[w.address], desktop(id))    -- экран вернулся: обратно
                home[w.address] = nil
            end
            if to and to ~= id then
                hl.dispatch(hl.dsp.window.move({ workspace = to, window = w, follow = false }))
            end
        end
    end

    for _, ws in ipairs(hl.get_workspaces()) do
        local m = ws.id > 0 and list[screen_of(ws.id)]
        if m and ws.monitor and ws.monitor.name ~= m.name then
            hl.dispatch(hl.dsp.workspace.move({ workspace = ws.id, monitor = m.name }))
        end
    end
    follow(now)
end

-- Hyprland сам ещё переставляет столы после этих событий, даём ему закончить
local function arrange_soon()
    hl.timer(arrange, { timeout = 150, type = "oneshot" })
end

hl.on("monitor.added", arrange_soon)
hl.on("monitor.removed", arrange_soon)
hl.on("workspace.active", function(ws)
    if ws and not ws.special and ws.id and ws.id > 0 then
        follow(desktop(ws.id), ws.monitor and ws.monitor.name)
    end
end)
-- при hyprctl reload экраны уже на месте и «monitor.added» не придёт
if #hl.get_monitors() > 0 then arrange_soon() end

desktops = D    -- глобально: панель зовёт через hyprctl dispatch
return D
