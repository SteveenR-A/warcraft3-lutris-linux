-- Hyprland Lua window rules for Warcraft III, W3Champions, and Battle.net.
-- Prevents maximize/fullscreen hijacking, keeps keyboard focus reliable across
-- workspaces, disables inactive dimming on the game window, and opens windows
-- in the current workspace (add `workspace = "N silent"` if you prefer pinning).

hl.window_rule({
    name           = "warcraft3-game",
    match          = { class = "^(steam_app_.*|warcraft iii\\.exe)$", title = "^Warcraft III$" },
    content        = "game",
    tile           = true,
    suppress_event = "maximize fullscreen",
    no_dim         = true,
})

hl.window_rule({
    name    = "w3champions-launcher",
    match   = { class = "^(steam_app_.*|w3champions\\.exe)$", title = "^W3Champions$" },
    content = "game",
    tile    = true,
})

hl.window_rule({
    name  = "battlenet-launcher",
    match = { class = "^(steam_app_.*|battle\\.net\\.exe)$", title = "^Battle\\.net$" },
    tile  = true,
})

hl.window_rule({
    name  = "battlenet-login",
    match = { class = "^(steam_app_.*|battle\\.net\\.exe)$", title = "^(Iniciar sesi.n en Battle\\.net|Battle\\.net Login)$" },
    tile  = true,
})
