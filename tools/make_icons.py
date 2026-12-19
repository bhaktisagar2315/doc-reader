import os, shutil
from PIL import Image
res='android/app/src/main/res'
shutil.rmtree(f'{res}/mipmap-anydpi-v26',ignore_errors=True)
src=Image.open('tools/icon-512.png').convert('RGBA')
for d,s in {'mdpi':48,'hdpi':72,'xhdpi':96,'xxhdpi':144,'xxxhdpi':192}.items():
    im=src.resize((s,s),Image.LANCZOS)
    for n in ('ic_launcher.png','ic_launcher_round.png','ic_launcher_foreground.png'):
        im.save(f'{res}/mipmap-{d}/{n}')
print('icons done')
