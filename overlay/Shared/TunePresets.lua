-- Presets and key registry for BFV Tonga-Bots AI Patch (Tonga-Bots-Tune v1.1.0).
-- Every key listed here is also present in Shared/Config.lua so native `!bots set` / `!bots reset` work seamlessly.

local Presets = {}

Presets.Order = { "vanilla", "balanced", "casual", "armour_friendly" }

Presets.Meta = {
    vanilla = {
        label = "原版对照 (Vanilla)",
        desc = "完全还原 Tonga-Bots 默认参数，用于对照测试",
    },
    balanced = {
        label = "标准平衡 (Balanced)",
        desc = "推荐默认：削弱远程锁枪与反坦集火，强化全员进点、坦克推进与洞穴防卡死",
    },
    casual = {
        label = "单人休闲 (Casual)",
        desc = "大幅放宽枪法与索敌容错，积极进点推进，适合单人轻松游玩",
    },
    armour_friendly = {
        label = "装甲友好 (Armour Friendly)",
        desc = "步兵保持标准对抗，重度抑制反坦克集火并强化载具推进",
    },
}

Presets.Definitions = {
    vanilla = {
        -- Module A: Infantry Aim & Firing
        AimErrorScale = 1.0,
        FarAimErrorMax = 0.55,
        LeadAccuracy = 1.0,
        EnablePitchTrim = true,
        ReactionTimeScale = 1.0,
        TurnRate = 4.0,
        BurstPauseScale = 1.0,
        HeadOnlySightRange = 80.0,

        -- Module B: Spotting & Concealment
        EngageRange = 100.0,
        AttackerRange = 150.0,
        ViewConeDeg = 120.0,
        NoticeTimeScale = 1.0,
        NoticeFarExtra = 0.0,
        ProneNoticeMult = 2.0,
        ProneMaxSpotRange = 150.0,
        StillNoticeMult = 1.0,
        HearingRange = 50.0,
        TeamSpotSharing = true,
        AutoWeaponRangeScale = 1.0,

        -- Module C: Anti-Tank Rework
        ATYieldToInfantryRange = 0.0,
        ATHuntNeedsSight = false,
        ATHuntRange = 120.0,
        ATViewConeDeg = 360.0,
        ATNoticeDelay = 0.0,
        ATMaxAttackersPerTank = 0,
        ATRocketMaxRange = 60.0,
        ATRocketErrorRad = 0.0,
        ATLeadAccuracy = 1.0,
        ATRocketCooldown = 6.0,
        LungeMineRange = 45.0,
        ATGrenadeRange = 25.0,
        AllowATMine = true,
        ATTargetsTransports = true,
        AssaultArmourShare = 0.50,
        ATMineEquipChance = 0.33,
        LungeMineEquipChance = 0.33,

        -- Module D: Vehicle Main Gun & Gunner MG
        TankSoldierRange = 150.0,
        TankArmourRange = 250.0,
        TankAimErrorRad = 0.0,
        TankFireCooldownScale = 1.0,
        GunnerFireRange = 120.0,
        StationaryMgRange = 115.0,
        GunnerWobbleScale = 1.0,

        -- Module E: Loadout & Class Restrictions + Damage Scale
        BannedWeapons = "",
        BannedGadgets = "",
        BanAssault = false,
        BanMedic = false,
        BanSupport = false,
        BanRecon = false,
        BotDamageToHumanScale = 1.0,

        -- Module F: Objectives, Tank Advance & Cave/Route Unstuck
        MaxGuardRatio = 0.33,
        GuardUncontestedFlags = true,
        PushIntoCaptureZone = false,
        TankStopToFightRange = 200.0,
        TankAdvanceWhenParked = false,
        FlankRouteChance = 0.50,
        AvoidSquadPathReuse = false,
        CaveUnstuckBoost = false,
    },

    balanced = {
        AimErrorScale = 2.8,
        FarAimErrorMax = 2.0,
        LeadAccuracy = 0.65,
        EnablePitchTrim = false,
        ReactionTimeScale = 1.6,
        TurnRate = 2.6,
        BurstPauseScale = 1.45,
        HeadOnlySightRange = 30.0,

        EngageRange = 65.0,
        AttackerRange = 100.0,
        ViewConeDeg = 96.0,
        NoticeTimeScale = 1.7,
        NoticeFarExtra = 0.6,
        ProneNoticeMult = 3.2,
        ProneMaxSpotRange = 42.0,
        StillNoticeMult = 1.5,
        HearingRange = 35.0,
        TeamSpotSharing = false,
        AutoWeaponRangeScale = 0.8,

        ATYieldToInfantryRange = 40.0,
        ATHuntNeedsSight = true,
        ATHuntRange = 55.0,
        ATViewConeDeg = 120.0,
        ATNoticeDelay = 2.0,
        ATMaxAttackersPerTank = 2,
        ATRocketMaxRange = 42.0,
        ATRocketErrorRad = 0.055,
        ATLeadAccuracy = 0.45,
        ATRocketCooldown = 20.0,
        LungeMineRange = 18.0,
        ATGrenadeRange = 16.0,
        AllowATMine = false,
        ATTargetsTransports = false,
        AssaultArmourShare = 0.35,
        ATMineEquipChance = 0.10,
        LungeMineEquipChance = 0.0,

        TankSoldierRange = 100.0,
        TankArmourRange = 190.0,
        TankAimErrorRad = 0.025,
        TankFireCooldownScale = 1.4,
        GunnerFireRange = 85.0,
        StationaryMgRange = 85.0,
        GunnerWobbleScale = 1.8,

        BannedWeapons = "",
        BannedGadgets = "",
        BanAssault = false,
        BanMedic = false,
        BanSupport = false,
        BanRecon = false,
        BotDamageToHumanScale = 1.0,

        MaxGuardRatio = 0.10,
        GuardUncontestedFlags = false,
        PushIntoCaptureZone = true,
        TankStopToFightRange = 55.0,
        TankAdvanceWhenParked = true,
        FlankRouteChance = 0.78,
        AvoidSquadPathReuse = true,
        CaveUnstuckBoost = true,
    },

    casual = {
        AimErrorScale = 4.5,
        FarAimErrorMax = 2.6,
        LeadAccuracy = 0.45,
        EnablePitchTrim = false,
        ReactionTimeScale = 2.2,
        TurnRate = 2.0,
        BurstPauseScale = 1.8,
        HeadOnlySightRange = 0.0,

        EngageRange = 50.0,
        AttackerRange = 75.0,
        ViewConeDeg = 85.0,
        NoticeTimeScale = 2.3,
        NoticeFarExtra = 1.0,
        ProneNoticeMult = 4.0,
        ProneMaxSpotRange = 30.0,
        StillNoticeMult = 2.0,
        HearingRange = 25.0,
        TeamSpotSharing = false,
        AutoWeaponRangeScale = 0.65,

        ATYieldToInfantryRange = 50.0,
        ATHuntNeedsSight = true,
        ATHuntRange = 0.0,
        ATViewConeDeg = 95.0,
        ATNoticeDelay = 3.0,
        ATMaxAttackersPerTank = 1,
        ATRocketMaxRange = 35.0,
        ATRocketErrorRad = 0.085,
        ATLeadAccuracy = 0.25,
        ATRocketCooldown = 30.0,
        LungeMineRange = 0.0,
        ATGrenadeRange = 12.0,
        AllowATMine = false,
        ATTargetsTransports = false,
        AssaultArmourShare = 0.28,
        ATMineEquipChance = 0.0,
        LungeMineEquipChance = 0.0,

        TankSoldierRange = 75.0,
        TankArmourRange = 150.0,
        TankAimErrorRad = 0.045,
        TankFireCooldownScale = 1.8,
        GunnerFireRange = 65.0,
        StationaryMgRange = 65.0,
        GunnerWobbleScale = 2.5,

        BannedWeapons = "",
        BannedGadgets = "LungeMine,AntiTank_Mine",
        BanAssault = false,
        BanMedic = false,
        BanSupport = false,
        BanRecon = false,
        BotDamageToHumanScale = 0.8,

        MaxGuardRatio = 0.08,
        GuardUncontestedFlags = false,
        PushIntoCaptureZone = true,
        TankStopToFightRange = 50.0,
        TankAdvanceWhenParked = true,
        FlankRouteChance = 0.80,
        AvoidSquadPathReuse = true,
        CaveUnstuckBoost = true,
    },

    armour_friendly = {
        AimErrorScale = 2.6,
        FarAimErrorMax = 1.9,
        LeadAccuracy = 0.65,
        EnablePitchTrim = false,
        ReactionTimeScale = 1.5,
        TurnRate = 2.7,
        BurstPauseScale = 1.4,
        HeadOnlySightRange = 30.0,

        EngageRange = 65.0,
        AttackerRange = 95.0,
        ViewConeDeg = 96.0,
        NoticeTimeScale = 1.6,
        NoticeFarExtra = 0.5,
        ProneNoticeMult = 3.0,
        ProneMaxSpotRange = 42.0,
        StillNoticeMult = 1.4,
        HearingRange = 35.0,
        TeamSpotSharing = false,
        AutoWeaponRangeScale = 0.8,

        ATYieldToInfantryRange = 55.0,
        ATHuntNeedsSight = true,
        ATHuntRange = 0.0,
        ATViewConeDeg = 90.0,
        ATNoticeDelay = 3.2,
        ATMaxAttackersPerTank = 1,
        ATRocketMaxRange = 34.0,
        ATRocketErrorRad = 0.08,
        ATLeadAccuracy = 0.30,
        ATRocketCooldown = 35.0,
        LungeMineRange = 0.0,
        ATGrenadeRange = 12.0,
        AllowATMine = false,
        ATTargetsTransports = false,
        AssaultArmourShare = 0.25,
        ATMineEquipChance = 0.0,
        LungeMineEquipChance = 0.0,

        TankSoldierRange = 90.0,
        TankArmourRange = 175.0,
        TankAimErrorRad = 0.03,
        TankFireCooldownScale = 1.5,
        GunnerFireRange = 80.0,
        StationaryMgRange = 80.0,
        GunnerWobbleScale = 1.8,

        BannedWeapons = "",
        BannedGadgets = "LungeMine,AntiTank_Mine",
        BanAssault = false,
        BanMedic = false,
        BanSupport = false,
        BanRecon = false,
        BotDamageToHumanScale = 1.0,

        MaxGuardRatio = 0.08,
        GuardUncontestedFlags = false,
        PushIntoCaptureZone = true,
        TankStopToFightRange = 45.0,
        TankAdvanceWhenParked = true,
        FlankRouteChance = 0.78,
        AvoidSquadPathReuse = true,
        CaveUnstuckBoost = true,
    },
}

Presets.Keys = {}
for key in pairs(Presets.Definitions.vanilla) do
    table.insert(Presets.Keys, key)
end
table.sort(Presets.Keys)

function Presets.FindName(name)
    if not name or name == "" then
        return nil
    end
    local lower = name:lower()
    for _, presetName in ipairs(Presets.Order) do
        if presetName:lower() == lower then
            return presetName
        end
    end
    return nil
end

function Presets.Get(name)
    local canonical = Presets.FindName(name)
    return canonical and Presets.Definitions[canonical] or nil, canonical
end

return Presets
