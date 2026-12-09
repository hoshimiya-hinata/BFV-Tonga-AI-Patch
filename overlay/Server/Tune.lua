-- Runtime AI balance helpers for BFV Tonga-Bots AI Patch (Tonga-Bots-Tune).
-- Keeps upstream module patches tiny while centralizing aim scaling, concealment, anti-tank gating, and bans.

local Config = require('../Shared/Config')
local Presets = require('../Shared/TunePresets')
local Clock = require('Clock')
local Log = require('Log')
local Stats = require('Stats')

local Tune = {}

local TWO_PI = 2 * math.pi

-- Per-round state (cleared on Level:Loaded via Tune.Reset).
local lastMotionTime = -1e9
local prevPos = {}        -- soldierId -> { x, z, at }
local soldierSpeed = {}   -- soldierId -> horizontal m/s
local atSeen = {}         -- "botId:vehicleId" -> Clock.now
local teamSeenVeh = {}    -- "team:vehicleId" -> Clock.now
local atNotice = {}       -- "botId:vehicleId" -> { progress, at }
local atClaims = {}       -- botId -> { team, vehicleId, expiresAt }
local banCache = {}       -- rawCsv -> { lowerTerms... }
local damageWriteWarned = false

function Tune.Reset()
    lastMotionTime = -1e9
    prevPos = {}
    soldierSpeed = {}
    atSeen = {}
    teamSeenVeh = {}
    atNotice = {}
    atClaims = {}
end

function Tune.Normal(sigma)
    if not sigma or sigma <= 0 then
        return 0.0
    end
    local u1 = math.max(math.random(), 1e-6)
    local u2 = math.random()
    return sigma * math.sqrt(-2 * math.log(u1)) * math.cos(TWO_PI * u2)
end

-- =========================================================================
-- Module A: Infantry Aim & Firing
-- =========================================================================

function Tune.TurnRate()
    return math.clamp(Config.TurnRate or 4.0, 0.4, 12.0)
end

function Tune.AimErrorScale()
    return math.max(0.05, Config.AimErrorScale or 1.0)
end

-- Replaces vanilla's `1 - 0.45 * clamp((d - 30) / 40, 0, 1)` so FarAimErrorMax=0.55 is exact vanilla
-- and values > 1.0 make bots less accurate at longer distances.
function Tune.FarAimFactor(distance)
    local farMax = Config.FarAimErrorMax
    if farMax == nil then
        farMax = 0.55
    end
    local t = math.clamp((distance - 30) / 40, 0, 1)
    return math.max(0.1, 1.0 + (farMax - 1.0) * t)
end

function Tune.LeadScale()
    return math.clamp(Config.LeadAccuracy ~= nil and Config.LeadAccuracy or 1.0, 0.0, 1.5)
end

function Tune.ReactionScale()
    return math.clamp(Config.ReactionTimeScale or 1.0, 0.2, 6.0)
end

function Tune.BurstPauseScale()
    return math.clamp(Config.BurstPauseScale or 1.0, 0.2, 6.0)
end

function Tune.EnablePitchTrim()
    return Config.EnablePitchTrim ~= false
end

function Tune.HeadOnlySightRange()
    return math.max(0.0, Config.HeadOnlySightRange ~= nil and Config.HeadOnlySightRange or 80.0)
end

-- =========================================================================
-- Module B: Spotting & Concealment
-- =========================================================================

function Tune.EngageRange()
    return math.max(5.0, Config.EngageRange or 100.0)
end

function Tune.AttackerRange()
    return math.max(5.0, Config.AttackerRange or 150.0)
end

local function coneCos(deg)
    deg = math.clamp(deg or 120.0, 15.0, 360.0)
    if deg >= 359.0 then
        return -1.1
    end
    return math.cos(math.rad(deg * 0.5))
end

function Tune.ViewConeCos()
    return coneCos(Config.ViewConeDeg or 120.0)
end

function Tune.HearingRange(towardObjective)
    local base = math.max(0.0, Config.HearingRange ~= nil and Config.HearingRange or 50.0)
    return towardObjective and base or (base * 0.6)
end

function Tune.TeamSpotSharing()
    return Config.TeamSpotSharing ~= false
end

function Tune.AutoWeaponRangeScale()
    return math.clamp(Config.AutoWeaponRangeScale or 1.0, 0.2, 2.0)
end

-- Lightweight per-snapshot horizontal speed tracker (zero raycasts) to detect stationary concealed targets.
function Tune.UpdateMotion(alive)
    local now = Clock.now
    if now - lastMotionTime < 0.15 then
        return
    end
    lastMotionTime = now
    for _, entry in ipairs(alive) do
        local p = entry.position
        local prev = prevPos[entry.id]
        if prev then
            local dt = now - prev.at
            if dt > 0.05 and dt < 2.0 then
                local dx, dz = p.x - prev.x, p.z - prev.z
                local spd = math.sqrt(dx * dx + dz * dz) / dt
                if spd < 20.0 then
                    local old = soldierSpeed[entry.id] or spd
                    soldierSpeed[entry.id] = old + (spd - old) * 0.5
                end
            end
        end
        prevPos[entry.id] = { x = p.x, z = p.z, at = now }
    end
end

function Tune.IsStill(soldierId)
    local spd = soldierSpeed[soldierId]
    return spd ~= nil and spd < 0.45
end

-- Silent prone soldier beyond ProneMaxSpotRange is treated as concealed (simulating grass/camo cheaply).
function Tune.IsProneConcealed(isProne, isFiring, isAttacker, distance)
    if not isProne or isFiring or isAttacker then
        return false
    end
    local maxRange = Config.ProneMaxSpotRange
    if maxRange == nil or maxRange >= 149.0 then
        return false
    end
    return distance > maxRange
end

function Tune.NoticeNeed(distance, isProne, soldierId, isFiring, isAttacker)
    local need = 0.1 + distance * 0.008
    local scale = math.clamp(Config.NoticeTimeScale or 1.0, 0.2, 6.0)
    local farExtra = math.max(0.0, Config.NoticeFarExtra or 0.0)
    if farExtra > 0 then
        local t = math.clamp((distance - 25.0) / 50.0, 0.0, 2.0)
        need = need * (1.0 + farExtra * t * t)
    end
    need = need * scale
    if isProne then
        need = need * math.max(0.5, Config.ProneNoticeMult or 2.0)
    end
    if not isFiring and not isAttacker and Tune.IsStill(soldierId) then
        need = need * math.max(0.5, Config.StillNoticeMult or 1.0)
    end
    return need
end

-- =========================================================================
-- Module C: Anti-Tank Rework
-- =========================================================================

function Tune.ATYieldRange()
    return math.max(0.0, Config.ATYieldToInfantryRange or 0.0)
end

function Tune.ATTargetsTransports()
    return Config.ATTargetsTransports ~= false
end

function Tune.ATInViewCone(me, targetPos)
    local minCos = coneCos(Config.ATViewConeDeg or 360.0)
    if minCos <= -1.0 then
        return true
    end
    local dx, dz = targetPos.x - me.feet.x, targetPos.z - me.feet.z
    local h = math.sqrt(dx * dx + dz * dz)
    if h < 4.0 then
        return true -- Point-blank vehicle is always felt/heard.
    end
    local cosA = (me.fwdX * dx + me.fwdZ * dz) / h
    return cosA >= minCos
end

function Tune.NoteVehicleSeen(team, botId, vehicleId)
    local now = Clock.now
    atSeen[tostring(botId) .. ":" .. tostring(vehicleId)] = now
    teamSeenVeh[tostring(team) .. ":" .. tostring(vehicleId)] = now
end

function Tune.WasVehicleSeen(team, botId, vehicleId, maxAge)
    if not Config.ATHuntNeedsSight then
        return true
    end
    maxAge = maxAge or 12.0
    local now = Clock.now
    local ownAt = atSeen[tostring(botId) .. ":" .. tostring(vehicleId)]
    if ownAt and now - ownAt <= maxAge then
        return true
    end
    if Tune.TeamSpotSharing() then
        local teamAt = teamSeenVeh[tostring(team) .. ":" .. tostring(vehicleId)]
        if teamAt and now - teamAt <= maxAge then
            return true
        end
    end
    return false
end

function Tune.CheckATNotice(botId, vehicleId, scanDt)
    local delay = Config.ATNoticeDelay or 0.0
    if delay <= 0.0 then
        return true
    end
    local key = tostring(botId) .. ":" .. tostring(vehicleId)
    local now = Clock.now
    local rec = atNotice[key]
    if not rec or now - rec.at > 1.5 then
        rec = { progress = 0.0, at = now }
        atNotice[key] = rec
    end
    rec.progress = rec.progress + math.max(scanDt or 0.25, 0.1)
    rec.at = now
    return rec.progress >= delay
end

function Tune.CanClaimVehicle(team, vehicleId, botId)
    local limit = Config.ATMaxAttackersPerTank or 0
    if limit <= 0 then
        return true
    end
    local now = Clock.now
    local count = 0
    for ownerId, claim in pairs(atClaims) do
        if now > claim.expiresAt then
            atClaims[ownerId] = nil
        elseif ownerId ~= botId and claim.team == team and claim.vehicleId == vehicleId then
            count = count + 1
        end
    end
    if count >= limit then
        Stats.Add("tuneATClaimCapped")
        return false
    end
    return true
end

function Tune.ClaimVehicle(team, vehicleId, botId, duration)
    if (Config.ATMaxAttackersPerTank or 0) <= 0 then
        return
    end
    atClaims[botId] = {
        team = team,
        vehicleId = vehicleId,
        expiresAt = Clock.now + (duration or 9.0),
    }
end

function Tune.ReleaseVehicle(botId)
    atClaims[botId] = nil
end

function Tune.DrawRocketError()
    local sigma = Config.ATRocketErrorRad or 0.0
    if sigma <= 0.0 then
        return 0.0, 0.0
    end
    return Tune.Normal(sigma), Tune.Normal(sigma * 0.75)
end

-- =========================================================================
-- Module D: Tank Main Gun & Mounted MG
-- =========================================================================

function Tune.TankSoldierRange()
    return math.max(15.0, Config.TankSoldierRange or 150.0)
end

function Tune.TankArmourRange()
    return math.max(20.0, Config.TankArmourRange or 250.0)
end

function Tune.DrawTankAimError()
    local sigma = Config.TankAimErrorRad or 0.0
    if sigma <= 0.0 then
        return 0.0, 0.0
    end
    return Tune.Normal(sigma), Tune.Normal(sigma * 0.65)
end

function Tune.TankCooldownScale()
    return math.clamp(Config.TankFireCooldownScale or 1.0, 0.3, 5.0)
end

function Tune.GunnerFireRange()
    return math.max(15.0, Config.GunnerFireRange or 120.0)
end

function Tune.StationaryMgRange()
    return math.max(15.0, Config.StationaryMgRange or 115.0)
end

function Tune.GunnerWobbleScale()
    return math.clamp(Config.GunnerWobbleScale or 1.0, 0.2, 6.0)
end

-- =========================================================================
-- Module E: Loadout & Class Bans + Optional Damage Scale
-- =========================================================================

local function parseBanCsv(csv)
    if not csv or csv == "" then
        return nil
    end
    local cached = banCache[csv]
    if cached ~= nil then
        return #cached > 0 and cached or nil
    end
    local list = {}
    for token in csv:gmatch("[^,]+") do
        local trimmed = token:match("^%s*(.-)%s*$")
        if trimmed and trimmed ~= "" then
            table.insert(list, trimmed:lower())
        end
    end
    banCache[csv] = list
    return #list > 0 and list or nil
end

function Tune.MatchesBanList(assetName, csv)
    local terms = parseBanCsv(csv)
    if not terms or not assetName then
        return false
    end
    local lower = tostring(assetName):lower()
    for _, term in ipairs(terms) do
        if lower:find(term, 1, true) then
            return true
        end
    end
    return false
end

function Tune.IsSlotAssetBanned(slot, assetName)
    if slot == 0 or slot == 1 then
        return Tune.MatchesBanList(assetName, Config.BannedWeapons)
    end
    return Tune.MatchesBanList(assetName, Config.BannedGadgets)
end

function Tune.IsClassBanned(className)
    local banned = {
        Assault = Config.BanAssault == true,
        Medic = Config.BanMedic == true,
        Support = Config.BanSupport == true,
        Recon = Config.BanRecon == true,
    }
    -- Never ban all 4 classes at once.
    if banned.Assault and banned.Medic and banned.Support and banned.Recon then
        return false
    end
    return banned[className] == true
end

function Tune.AssaultArmourShare()
    return math.clamp(Config.AssaultArmourShare or 0.50, 0.0, 0.85)
end

function Tune.ScaleBotDamageToHuman(hook, soldier, info, giverInfo, getBot)
    local scale = Config.BotDamageToHumanScale
    if scale == nil or math.abs(scale - 1.0) < 1e-4 then
        return
    end
    local giver = giverInfo and giverInfo.giver
    local victimPlayer = soldier and soldier.player
    if not giver or not victimPlayer or giver == victimPlayer then
        return
    end
    if not getBot or not getBot(giver) or getBot(victimPlayer) then
        return -- Only scale AI -> human damage.
    end
    local dmg = info and info.damage or 0
    if dmg <= 0 then
        return
    end
    local ok, err = pcall(function()
        info.damage = dmg * math.clamp(scale, 0.05, 3.0)
        if hook and hook.Pass then
            hook:Pass(soldier, info, giverInfo)
        end
    end)
    if not ok and not damageWriteWarned then
        damageWriteWarned = true
        Log.Warn("[Tune] BotDamageToHumanScale unsupported on this TONGA build: " .. tostring(err))
    end
end

-- =========================================================================
-- Module F: Objectives, Tank Advance & Cave / Route Unstuck
-- =========================================================================

function Tune.GuardBudget(n, singleFrontHeld)
    local ratio = Config.MaxGuardRatio
    if ratio == nil then
        ratio = 0.33
    end
    -- Preserve exact vanilla singleFrontHeld cap only when ratio >= 0.30.
    local budget = math.min(math.floor(n * math.clamp(ratio, 0.0, 0.5)), n - 1)
    if singleFrontHeld and n >= 12 and ratio >= 0.30 then
        local maxAssault = math.max(10, math.min(13, math.ceil(n * 0.52)))
        budget = math.min(n - 1, math.max(budget, n - maxAssault))
    end
    return math.max(0, budget)
end

function Tune.GuardUncontestedFlags()
    return Config.GuardUncontestedFlags ~= false
end

function Tune.PushIntoCaptureZone()
    return Config.PushIntoCaptureZone == true
end

function Tune.TankStopRange(targetIsVehicle, vanillaArmour, vanillaSoldier)
    local cap = Config.TankStopToFightRange
    if cap == nil then
        cap = 200.0
    end
    local vanilla = targetIsVehicle and (vanillaArmour or 200.0) or (vanillaSoldier or 120.0)
    return math.min(vanilla, math.max(0.0, cap))
end

function Tune.TankAdvanceWhenParked()
    return Config.TankAdvanceWhenParked == true
end

function Tune.FlankSettings(crowdedLane)
    local base = Config.FlankRouteChance
    if base == nil then
        base = 0.50
    end
    base = math.clamp(base, 0.0, 0.95)
    local prob = crowdedLane and math.min(0.95, base + 0.15) or base
    -- Start flanking earlier when route spreading is raised, breaking single-corridor cave jams.
    local minDist = base > 0.55 and 38.0 or 68.0
    local crowdedDist = base > 0.55 and 32.0 or 60.0
    return prob, minDist, crowdedDist
end

function Tune.ShouldReuseSquadPath(bot, nav)
    if Config.AvoidSquadPathReuse ~= true then
        return true
    end
    if (nav and nav.failed and nav.failed > 0) or (bot and bot.steer and (bot.steer.stuckStreak or 0) > 0) then
        return false
    end
    return math.random() < 0.20
end

function Tune.CaveUnstuckBoost()
    return Config.CaveUnstuckBoost == true
end

-- =========================================================================
-- Module G: Preset Application & Summary Helpers
-- =========================================================================

function Tune.ApplyPreset(name)
    local def, canonical = Presets.Get(name)
    if not def then
        return nil, "unknown preset (use: " .. table.concat(Presets.Order, ", ") .. ")"
    end
    for key, value in pairs(def) do
        Config[key] = value
    end
    Config.TunePreset = canonical
    return canonical, Presets.Meta[canonical]
end

function Tune.PresetNames()
    return Presets.Order
end

function Tune.SummaryLine()
    return string.format(
        "preset=%s | AimErr=%.1fx FarMax=%.2fx Lead=%.2f React=%.1fx | Engage=%.0fm Atk=%.0fm Cone=%.0fdeg | AT:Yield=%.0fm Hunt=%.0fm(Sight=%s) MaxAtk=%d Rocket=%.0fm/%.0fs Err=%.3f",
        tostring(Config.TunePreset or "custom"),
        Config.AimErrorScale or 1,
        Config.FarAimErrorMax or 0.55,
        Config.LeadAccuracy or 1,
        Config.ReactionTimeScale or 1,
        Config.EngageRange or 100,
        Config.AttackerRange or 150,
        Config.ViewConeDeg or 120,
        Config.ATYieldToInfantryRange or 0,
        Config.ATHuntRange or 120,
        tostring(Config.ATHuntNeedsSight == true),
        Config.ATMaxAttackersPerTank or 0,
        Config.ATRocketMaxRange or 60,
        Config.ATRocketCooldown or 6,
        Config.ATRocketErrorRad or 0
    )
end

function Tune.LiveStatsLine()
    local shots, hits = Stats.Get("shots"), Stats.Get("hits")
    local pct = shots > 0 and (100 * hits / shots) or 0
    return string.format(
        "命中 %d/%d (%.1f%%) [<15:%d/%d 15-40:%d/%d 40-80:%d/%d >80:%d/%d] | 反坦 火箭%d 刺雷%d 地雷%d 命中载具%d 并发拦截%d | 坦克主炮%d",
        hits, shots, pct,
        Stats.Get("hitsUnder15"), Stats.Get("shotsUnder15"),
        Stats.Get("hits15to40"), Stats.Get("shots15to40"),
        Stats.Get("hits40to80"), Stats.Get("shots40to80"),
        Stats.Get("hitsOver80"), Stats.Get("shotsOver80"),
        Stats.Get("rocketsStarted"), Stats.Get("lungeCharges"), Stats.Get("minesPlaced"),
        Stats.Get("armourHits"), Stats.Get("tuneATClaimCapped"),
        Stats.Get("tankShots")
    )
end

return Tune
