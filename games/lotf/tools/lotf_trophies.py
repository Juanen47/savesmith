"""The trophies of Lords of the Fallen, what a save says about them, and how to have the game give one.

The PS5 keeps the trophies, not the save. What the save has is the game's own quest flags, a JSON text inside WorldState:
"GameState.Flags.Quest.<quest>.Status" is 1 while the quest is open and 2 once it is completed, and the quests behind the
collections leave one flag per piece found. Their names aren't those of the trophies ("MasterOfArmors" is Ironclad), so
only the ones whose flags leave no doubt are used (DONE, PIECES). For the rest the save says nothing Savesmith can trust.

Seen on a real save: the shape, and that items added to the inventory get their flags when the game loads the save. That
way the quests of Honed to Perfection and of nine collections went from 1 to 2 and their trophies popped.
A quest under Achievement whose only step is written as completed is closed by the game when it loads the save, and its
trophy pops: tested on a PS5 with 38 of them at once, and then the last seven. Nothing else of the story changes. MARK has the ones whose trophy is
known; BOSSES those of the bosses, Fallen (039) and Utmost Insight (019), given all together as which is which isn't known. The ones of the game modifiers stayed
open, and the online ones are left out on purpose.
Trophy names and numbers are the game's; the requirements, after PowerPyx's trophy guide, in our own words.
"""
import json

import lotf_save as S

QUEST = 'GameState.Flags.Quest.'
PIECE = 'GameState.Flags.Persistent.Quest.Quest_Achievement_%s.Step.0.QT_'

# trophy: the quest that is completed (status 2) when its condition is met
DONE = {
    '001': 'Achievement.Pathfinder', '004': 'Achievement.ChampionOfWar', '005': 'Achievement.MasterOfArmors',
    '006': 'Achievement.UmbralErudite', '008': 'Achievement.RangedSpecialist', '009': 'Achievement.MasterOfTheFlame',
    '010': 'Achievement.KeeperOfTheLight', '011': 'Achievement.BringerOfDeath',
    '007': 'Achievement.TreasureKeeper', '012': 'Achievement.ToolsSpecialist', '015': 'Achievement.GodSlayerWeapon', '013': 'Achievement.CordialSalute',
    '036': 'Kill.Boss.LampHunter', '039': 'Kill.Boss.TrueAdyr', '052': 'Ending.Rhogar', '053': 'Ending.Radiant',
    '054': 'Ending.Umbral', '063': 'Achievement.ATraceOfVenom',
    '065': 'Achievement.GameModifiers.FickleFortune', '067': 'Achievement.GameModifiers.InefficientMedicine',
    '068': 'Achievement.GameModifiers.TrailOfTheDead', '069': 'Achievement.GameModifiers.MakingDo',
    '073': 'Achievement.GameModifiers.ComeWhatMay', '074': 'Achievement.GameModifiers.AGruellingJourney',
    '075': 'Achievement.GameModifiers.LordOfSlaughter', '076': 'Achievement.GameModifiers.Indomitable',
    '077': 'Achievement.GameModifiers.AlteredProspects', '086': 'Achievement.HardMode.DefeatGeneralEngstrom',
    '087': 'Achievement.HardMode.CompleteHardMode',
}
# trophy: (the quest that notes each piece, how many it asks for: PowerPyx's lists of October 2023, or the pieces a save
# had when the trophy popped; None if not known)
PIECES = {'001': ('Pathfinder', 20), '004': ('ChampionOfWar', 212), '005': ('MasterOfArmors', 327),
          '007': ('TreasureKeeper', 85), '012': ('ToolsSpecialist', 44), '013': ('CordialSalute', None),
          '006': ('UmbralErudite', 15), '008': ('RangedSpecialist', 17), '009': ('MasterOfTheFlame', 20),
          '010': ('KeeperOfTheLight', 20), '011': ('BringerOfDeath', 19)}
LEVEL = {'058': 100}
MARK = {
    '001': 'Pathfinder', '002': 'DeathIsTheStart', '003': 'TheEndlessCycle', '014': 'RadiantBlood', '015': 'GodSlayerWeapon',
    '016': 'ForgottenCraft', '017': 'RuneAdept', '018': 'LampCrafter', '027': 'WarPaint', '056': 'YourSoulIsMine',
    '057': 'SafeHaven', '060': 'MemoryOfAGloriousLord', '061': 'VisionsOfThePast',
    '041': 'AssertiveInvestigation', '042': 'TrueDevotion', '043': 'TheArtOfCrafting', '044': 'BrokenHearts',
    '045': 'BrothersUnited', '046': 'LostLegacy', '047': 'DivineReverence', '048': 'FailedPilgrimage',
    '049': 'TormentedMarriage', '050': 'RestingPlace', '051': 'DarkCrusader', '052': 'ChampionOfChaos',
    '053': 'InLightWeWalk', '054': 'WorldEater', '063': 'ATraceOfVenom',
    '083': 'HardMode.DeathBringsTruth', '084': 'HardMode.DefeatFidelitasKnight',
    '085': 'HardMode.DefeatUmbralAssassin_MiniBosses', '086': 'HardMode.DefeatGeneralEngstrom', '087': 'HardMode.CompleteHardMode',
}
BOSSES = ('APlaceCalledHome', 'NoMerci', 'FrozenHeart', 'ConflictedGeminis', 'DimmingLight', 'ShadowsInTheSky', 'TorturedSoul',
          'DeathBringsTruth', 'DeepInTheDark', 'BountyHunter',
          'LampsConverge', 'SaviorOfSouls', 'OathOfProtection', 'TheFallenLord', 'RiteOfCommunion', 'EverlastingVow',
          'DescendantOfTheLord')

# number, name, group, tags (m: can be missed, o: needs to be online), what to do
TROPHIES = (
    ('052', 'Lord of the Risen', 'ending', 'm',
     'Don’t cleanse any beacon. After the Sundered Monarch, take the rune from Adyr’s effigy, overload the '
     'five beacons with it, the Empyrean last, and use it on Judge Cleric.'),
    ('053', 'In Light we Walk', 'ending', 'm',
     'Cleanse all five beacons and finish the game. The simplest of the three endings.'),
    ('054', 'Back to the Void', 'ending', 'm',
     'Don’t cleanse any beacon. Follow the Mother’s Lull quest from the well in Revelation Depths, and '
     'never touch the rooted door of Bramis Castle with the normal rune. It costs you most characters, '
     'Gerlinde included: upgrade first.'),
    ('038', 'A Hunger Sated', 'ending', 'm',
     'Only in the Umbral ending. She is one of the hardest bosses. Buy what you need from Molhu before the '
     'last step.'),
    ('039', 'Fallen', 'ending', 'm',
     'Only in the Radiant ending, once all the beacons are cleansed.'),
    ('050', 'The Last Step', 'ending', 'm',
     'Only on the way to the Umbral ending. Talk to the Iron Wayfarer every time you meet him.'),
    ('042', 'Part of the Divine', 'ending', 'm',
     'Only on the way to the Adyr ending: cleansing a beacon breaks it. Talk to Damarose in each place, '
     'bring her the saw from the Cistern and the flesh of three bosses.'),
    ('051', 'Vengeful Reflection', 'quest', 'm',
     'Beat the Lightreaper in Upper Calrath with Isaac at your side, so don’t kill him earlier. Follow '
     'Isaac’s stigmas first. Not in the same playthrough as Kukajin’s quest.'),
    ('063', 'A Trace of Venom', 'quest', 'm',
     'Free Kukajin in Forsaken Fen with a Radiant healing spell, call her for the seven main bosses and '
     'pay her after each one. Not in the same playthrough as Isaac’s quest.'),
    ('044', 'Moving On', 'quest', 'm',
     'Talk to Byron in Pilgrim’s Perch, Forsaken Fen and Sunless Skein. After the Skinstealer, don’t take '
     'the lift to Upper Calrath: first talk to Winterberry in Revelation Depths and go back to Byron.'),
    ('045', 'Hero Worship', 'quest', 'm',
     'Talk to Drustan in Fitzroy’s Gorge and Lower Calrath before you open the way to the Fief of the '
     'Chill Curse. There, light his campfire and look at his stigma.'),
    ('047', 'Faithful', 'quest', 'm',
     'Find the two pieces of the banner, in the Manse and the Abbey, and give them to Stomund before you '
     'open the big door to the Empyrean.'),
    ('048', 'Without Purpose', 'quest', 'm',
     'Talk to Thehk-Ihir at every camp he sets up. It ends after Judge Cleric.'),
    ('049', 'A Queen’s Rest', 'quest', 'm',
     'Free the prisoner of Skyrest Bridge and bring her, in time, the eyeball, the letter and the cloth. '
     'Give her the cloth before the Sundered Monarch.'),
    ('043', 'Travels Resumed', 'quest', 'm',
     'Give the third rune tablet to Sparky, not to Gerlinde.'),
    ('041', 'The Price of Knowledge', 'quest', '',
     'Bring Dunmire the items he asks for. You can do it at any point of the playthrough.'),
    ('046', 'Antanas’ Legacy', 'quest', '',
     'Talk to Andreas after the Spurned Progeny and find his book of lineage. He ends up fighting you in '
     'Upper Calrath.'),
    ('004', 'Weapon Collector', 'collect', 'm',
     'Shields count too. You need one character and the three endings. Don’t sell any: a player says they '
     'must all be in the inventory at once.'),
    ('005', 'Ironclad', 'collect', 'm',
     'One character and the three endings. Many pieces are random drops; the ones from the online shrines '
     'aren’t needed.'),
    ('007', 'Trinket Collector', 'collect', 'm',
     'One character and the three endings: some come from quests that can be missed.'),
    ('006', 'What Sights Contained Within', 'collect', 'm',
     'One of them is the reward of Byron’s quest, which can be missed.'),
    ('013', 'Gesture Collector', 'collect', 'mo',
     'One character and the three endings. Three of them come from the shrines and only online.'),
    ('009', 'Inferno Adept', 'collect', 'm',
     'One character and the three endings: some come from quests and endings.'),
    ('010', 'Radiant Adept', 'collect', 'm',
     'One character and the three endings: some come from quests and endings.'),
    ('011', 'Umbral Adept', 'collect', 'm',
     'One character and the three endings: some come from quests and endings.'),
    ('008', 'Ammunition Collector', 'collect', '',
     'Arrows, bolts and the rest. One playthrough is enough.'),
    ('012', 'Throwable Collector', 'collect', '',
     'One playthrough is enough.'),
    ('061', 'Lingering Moments', 'collect', 'm',
     'It takes at least two playthroughs, as the final bosses have their own stigma. Those of Isaac, '
     'Drustan and the Iron Wayfarer come from their quests.'),
    ('001', 'Wayfarer', 'collect', '',
     'The 20 areas. If it doesn’t come up at the end, players got it by walking in and out of Revelation '
     'Depths until its name showed.'),
    ('040', 'None Shall be Spared', 'boss', 'm',
     'The optional ones too, all with the same character. It takes the three endings.'),
    ('036', 'Hunt’s End', 'boss', 'm',
     'The guide says to beat him before Upper Calrath: in the Defiled Sepulchre, Fitzroy’s Gorge or the '
     'Fief of the Chill Curse, with one try in each. Some players say the last fight in Upper Calrath '
     'counts too.'),
    ('028', 'Rise and Fall', 'boss', '',
     'Comes with the story.'),
    ('029', 'Together in Death', 'boss', '',
     'Comes with the story.'),
    ('030', 'Burying the Past', 'boss', '',
     'Comes with the story.'),
    ('031', 'Unwanted', 'boss', '',
     'Comes with the story.'),
    ('032', 'Unbroken to the End', 'boss', '',
     'Comes with the story.'),
    ('033', 'Wings of Grief', 'boss', '',
     'Comes with the story.'),
    ('034', 'Twin Faces of Sin', 'boss', '',
     'Comes with the story.'),
    ('035', 'Judgement', 'boss', '',
     'Comes with the story.'),
    ('037', 'The King is Dead', 'boss', '',
     'Comes with the story.'),
    ('055', 'A Shadow Dispelled', 'boss', '',
     'It appears when you stay in Umbral until the gauge turns red.'),
    ('002', 'A Veil Lifted', 'any', '',
     'Comes with the story: the first death counts.'),
    ('003', 'Lost and Found', 'any', '',
     'Die, go back and pick up the vigor you dropped.'),
    ('062', 'A Rest Among the Dead', 'any', '',
     'Comes with the story, after Pieta.'),
    ('057', 'Thriving in Darkness', 'any', '',
     'Plant one in a flowerbed, where the lamp’s icon glows blue.'),
    ('056', 'Essence of Death', 'any', '',
     'Pull out an enemy’s soul with the lamp, hit it until it breaks and finish it off.'),
    ('027', 'Shades of Violence', 'any', '',
     'Dye any piece of armour from the Tinct tab.'),
    ('060', 'The Past Shapes the Present', 'any', '',
     'The bowl is in Pilgrim’s Perch, in an Umbral belly near the Belltower.'),
    ('014', 'Salvation in Blood', 'any', '',
     'Bring Pieta 20 Saintly Quintessences.'),
    ('018', 'Carving Out Victory', 'any', '',
     'Bring Molhu the three chisels: Lower Calrath, the Fief of the Chill Curse and the Manse, all in '
     'Umbral.'),
    ('019', 'Utmost Insight', 'any', '',
     'With the lamp fully upgraded, ask Molhu to fit three Umbral Eyes.'),
    ('015', 'Honed to Perfection', 'any', '',
     'Raise a weapon to +10 with Gerlinde.'),
    ('016', 'Rune Novice', 'any', '',
     'Give Gerlinde the rune tablet from the cave in Fitzroy’s Gorge.'),
    ('017', 'Rune Master', 'any', '',
     'It takes the three rune tablets. Fill the three slots of a weapon or shield.'),
    ('058', 'Seasoned', 'any', '',
     'Level up at any Vestige.'),
    ('020', 'Comrades', 'online', 'o',
     'Call another player from a Vestige.'),
    ('021', 'Shared Triumph', 'online', 'o',
     'Any boss will do.'),
    ('022', 'Vengeance for the Fallen', 'online', 'o',
     'Use the lamp on a red lamp on the ground and kill the enemy it leads you to.'),
    ('023', 'No Mercy', 'online', 'o',
     'Invade another player from a Vestige and win.'),
    ('024', 'Infernal Offerings', 'online', 'o',
     'At the Shrine of Adyr, 10 at once. You get 9 for each win against a player.'),
    ('025', 'Radiant Offerings', 'online', 'o',
     'At the Shrine of Orius in Skyrest Bridge, 10 at once. You get 15 for beating a boss in someone '
     'else’s game.'),
    ('026', 'Umbral Offerings', 'online', 'o',
     'At the Shrine of the Putrid Mother in Skyrest Bridge, in Umbral, 10 at once. You get 3 for each '
     'player you avenge.'),
    ('077', 'Altered Prospects', 'extra', '',
     'Start a game with any modifier.'),
    ('065', 'Fickle Fortune', 'extra', '',
     'Reach an ending with pre-upgraded weapons and random loot.'),
    ('067', 'Inefficient Medicine', 'extra', '',
     'Reach an ending with Ironman and withered healing.'),
    ('068', 'Trail of the Dead', 'extra', '',
     'Reach an ending with random enemies and withered healing.'),
    ('069', 'Making Do', 'extra', '',
     'Reach an ending with withered healing and random loot.'),
    ('073', 'Come What May', 'extra', '',
     'Reach an ending with random loot and random enemies.'),
    ('074', 'A Gruelling Journey', 'extra', '',
     'Reach an ending with tremendous vestige decay and Ironman.'),
    ('075', 'Lord of Slaughter', 'extra', '',
     'Reach an ending with Ironman and more enemies.'),
    ('076', 'Indomitable', 'extra', '',
     'Reach an ending with random enemies and loot, more enemies and tremendous vestige decay.'),
    ('084', 'Promise Kept', 'extra', '',
     'Beat the Unbroken Promise in Veteran mode.'),
    ('083', 'The Worm Stirs', 'extra', '',
     'Beat Elianne the Starved in Veteran mode.'),
    ('085', 'Brought Low', 'extra', '',
     'Beat the three Bringers of the Cistern in Veteran mode.'),
    ('086', 'Adyr’s Chosen', 'extra', '',
     'Beat General Engstrom in Veteran mode.'),
    ('087', 'Conqueror of Hardships', 'extra', '',
     'Reach an ending in Veteran mode.'),
)


def flags(b):
    """The game's flags in a save."""
    try:
        f = json.loads(S.world_flags(b))
    except json.JSONDecodeError:
        raise S.FormatError('unexpected flags') from None
    if not isinstance(f, dict):
        raise S.FormatError('unexpected flags')
    return f


def _open(f, quest):
    """Whether the save has this Achievement quest, still open and with its step to do."""
    q = QUEST + 'Achievement.' + quest
    return f.get(q + '.Status') == 1 and f.get(q + '.Step.0.Completed') == 0


def with_marks(b, ids):
    """A copy of the save where the game will give these trophies: numbers of MARK, or 'bosses'."""
    f = flags(b)
    quests = [q for i in ids for q in (BOSSES if i == 'bosses' else (MARK[i],))]
    return S.with_flags(b, {QUEST + 'Achievement.%s.Step.0.Completed' % q: 1 for q in quests if _open(f, q)})


def read(f, level):
    """{'list': [...], 'beacon': whether a beacon was cleansed}. `have` is None where the save doesn't tell."""
    def done(quest):
        status = f.get(QUEST + quest + '.Status')
        return None if status is None else status == 2

    out = []
    for n, name, group, tags, how in TROPHIES:
        t = {'id': n, 'name': name, 'group': group, 'missable': 'm' in tags, 'online': 'o' in tags, 'how': how,
             'have': done(DONE[n]) if n in DONE else level >= LEVEL[n] if n in LEVEL else None, 'count': None, 'of': None,
             'can': n in MARK and _open(f, MARK[n])}
        if n in PIECES:
            quest, t['of'] = PIECES[n]
            t['count'] = sum(1 for k, v in f.items() if v and k.startswith(PIECE % quest))
        elif n in LEVEL:
            t['count'], t['of'] = level, LEVEL[n]
        out.append(t)
    return {'list': out, 'bosses': sum(_open(f, q) for q in BOSSES), 'beacon': done('Beacon.FirstCleansed')}
