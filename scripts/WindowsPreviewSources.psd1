@{
    SetupRevision = 4
    LinuxName = 'TocaRecomp'
    GameTitle = 'TOCA Race Driver 3'
    GameArchive = 'RDH'
    GamePrefix = 'toca'
    Backend = @{
        File = 'ps2-native-recomp-e5728d994ca47bf59c842d82a982723facb08b56.zip'
        Repository = 'PipeKnight/ps2nr'
        SHA256 = '102203951C2F662D8C2C074B61D54A6679B81002BD50A11E7F44F7AA9E3C676D'
        Directory = 'ps2-native-recomp-e5728d994ca47bf59c842d82a982723facb08b56'
    }
    Chd = @{
        File = 'libchdr-v0.3.0.tar.gz'
        Url = 'https://codeload.github.com/rtissera/libchdr/tar.gz/93d8c239ff0d4e8d7722985992649fce12d2463b'
        SHA256 = 'F38FB1B3E907C8927271A57AD6E3C02347EAA2D5803F910880B4B3C3021B3657'
        Directory = 'libchdr-93d8c239ff0d4e8d7722985992649fce12d2463b'
    }
    Patches = @()
    ReferencePatches = @()
    SetupPatches = @()
    ReferenceSerial = 'SLUS-21182'
    ReferenceElf = 'b79e760bb20d0c83b85e6b5250228f2d'
    ReferenceLayout = 'be777ae0d85bdec087e73a60a5ef16fe'
    DependencyArchives = @(
        'busybox-w64u-FRP-6075-g169694ebd.exe'
        'cmake-4.4.4-windows-x86_64.zip'
        'dxc_2026_09_29.zip'
        'llvm-mingw-20260908-ucrt-x86_64.zip'
        'MinGit-2.56.0.2-64-bit.zip'
        'ninja-win.zip'
        'python-3.13.16-embed-amd64.zip'
        'SDL2-devel-2.32.10-mingw.zip'
        'wgpu-windows-x86_64-gnu-release.zip'
    )
}
