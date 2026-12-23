"""What the shared code needs to know about a PS5 game: its title IDs and the encrypted save images it uses.

Each game folder (games/<id>/) defines one PS5Game and passes it to ps5crypt, ps5link and flows.
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class PS5Game:
    id: str                 # folder name under games/, also the download folder name
    name: str               # shown to the user
    titles: tuple           # PS5 title IDs (PPSA...), the user's region first
    main: str               # the encrypted image that holds the game's saves (sdimg_<name>)
    backup: str = ''        # the PS5's own backup copy of it (sdimg_sce_bu_<name>), if the game has one
    extras: tuple = ()      # other images in the download, sent back unchanged (settings, profiles)
    each: str = ''          # pattern of the save images when each one holds its own save (rotating copies, slots)
    save_ext: str = ''      # extension of the game's save files, to check a decrypt result ('' = no check)

    @property
    def folders(self):
        """The images that are decrypted, edited and encrypted again (main, then backup)."""
        return (self.main, self.backup) if self.backup else (self.main,)

    def images_in(self, names):
        """The save images among `names` for a game with `each`; for the others always `folders`."""
        return tuple(sorted(n for n in names if re.fullmatch(self.each, n))) if self.each else self.folders
