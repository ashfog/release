"""Fetch the exact 82 orchestral recordings used by this project, or verify offline."""

import argparse
import hashlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote
from urllib.request import urlopen


REVISION = "440300901dfe9275fd84e0b7763af1f8443ae62e"
ROOT = "https://raw.githubusercontent.com/sgossner/VSCO-2-CE/" + REVISION + "/"

# Versilian Studios / VSCO 2 Community Edition. CC0-1.0.
# Instrument folder, repository path, byte length, SHA-256 of the original WAV.
FILES = [
    ("air", "Percussion/susCymb1-bow-1.wav", 2873478, "181f906018e2cc53a82eb73f209894fa07a4b1fb8718aa5b38ad0e15610489d3"),
    ("air", "Percussion/susCymb1-cresc-Short_v1.wav", 2121550, "69be3ba323fffc6d012602274f61dfd40519ca9b908a1bfe0926bbd0dd526983"),
    ("air", "Percussion/susCymb1-hit-bell_pp.wav", 1300206, "4b1eae9ea4bef2fa129ebc519d26047f599406ba44e2e058744b08894fdff238"),
    ("bass", "Strings/Solo Contrabass/SusNV/BKCtbss_SusNV_A#0_v1_rr1.wav", 1861432, "b3800588b7aeff8f0c81998bdc4bfe47b3fc3e621f166de3df68f614a9f53afd"),
    ("bass", "Strings/Solo Contrabass/SusNV/BKCtbss_SusNV_A1_v1_rr1.wav", 1249496, "06057880075d08c3f5a9df78bb7ec07f4cd41bd26e09a69f7a2e92cc66f308d9"),
    ("bass", "Strings/Solo Contrabass/SusNV/BKCtbss_SusNV_C1_v1_rr1.wav", 1458252, "c930941735e707b109878f4734110412ebe26b983c2b3e300510175aedf5e61c"),
    ("bass", "Strings/Solo Contrabass/SusNV/BKCtbss_SusNV_D1_v1_rr1.wav", 2548840, "d07634bec7bb0d736375bfb0c514f3d7586d9a625c4f56f4936556e247b33812"),
    ("bass", "Strings/Solo Contrabass/SusNV/BKCtbss_SusNV_E0_v1_rr1.wav", 2852456, "b510c6c2eb4fb0acba5eaaaa703ebe19025cad3749f645c41f883e4217b338fa"),
    ("bass", "Strings/Solo Contrabass/SusNV/BKCtbss_SusNV_E1_v1_rr1.wav", 2824612, "90428ce30d89c2eab94187a2d2c589758bc7027b8f0c8d3e2cce165972f60e21"),
    ("bass", "Strings/Solo Contrabass/SusNV/BKCtbss_SusNV_F#0_v1_rr1.wav", 2224156, "416f46ccdf1c27cc15767c1f1053a2246a690e8e1b150fc8f08da4548e7f2ca4"),
    ("bass", "Strings/Solo Contrabass/SusNV/BKCtbss_SusNV_F#1_v1_rr1.wav", 1322048, "a678ba2e2399b7da502628962575e904127d5f5a2a68a6ab6c4237c7281dee4b"),
    ("bass", "Strings/Solo Contrabass/SusNV/BKCtbss_SusNV_G#1_v1_rr1.wav", 1342128, "c7adf9c807d5425e3ce88246a5ad716fdfa573b6b1185540052a5b5cf8118ac8"),
    ("bass", "Strings/Solo Contrabass/SusNV/BKCtbss_SusNV_G0_v1_rr1.wav", 1881520, "d363b0e026cae6e86dcb60e353672fbec2f1bab9e8ee4c95903d9fa83fd47606"),
    ("bow", "Strings/Cello Section/spic/spic_A2_v1_RR1.wav", 421418, "9d7cde1e9785f468091783946954c390556b72f1e80098f69b0cab38fd64ed08"),
    ("bow", "Strings/Cello Section/spic/spic_A2_v1_RR2.wav", 356546, "d465597ad9b4ca4ae97b7a510e21fed0376de99654708251c065eea8e1a27fd6"),
    ("bow", "Strings/Cello Section/spic/spic_B1_v1_RR1.wav", 460220, "f0c46e179f8b76c07097ff6ae1fe7582b05865cdbb6ff3bba9bec51c68fcb99f"),
    ("bow", "Strings/Cello Section/spic/spic_B1_v1_RR2.wav", 503720, "43e7f6f85ca9786063853f2d285918937e446cc076be032db1fbbf4434ff24e2"),
    ("bow", "Strings/Cello Section/spic/spic_C1_v1_RR1.wav", 825956, "3c583eb33a74d04a51a12a933bc9c6b8cf5af0d828f14d374791d8a5c98a06d5"),
    ("bow", "Strings/Cello Section/spic/spic_C1_v1_RR2.wav", 851288, "61d4f046df040b0ed911b170e5709e5c098483434012996805f4e36928150678"),
    ("bow", "Strings/Cello Section/spic/spic_D2_v1_RR1.wav", 394016, "6fe41bb3cf9212480ce2e856b5da3971267f75d64b629e90224cc9c6deeb1cb2"),
    ("bow", "Strings/Cello Section/spic/spic_D2_v1_RR2.wav", 371936, "2bbe3fe396003bb294b9051d2d5f206d850bca129a748e9328b16dc893d7bdc3"),
    ("bow", "Strings/Cello Section/spic/spic_E1_v1_RR1.wav", 302264, "c826628be6c5270374fd6ccda92dcc3c1da98aaadcde324839d5e83ba16483b0"),
    ("bow", "Strings/Cello Section/spic/spic_E1_v1_RR2.wav", 359180, "526af2294def3dcaf27ca20156579074995f65fca22604a48bf08efe3aead497"),
    ("bow", "Strings/Cello Section/spic/spic_F2_v1_RR1.wav", 286550, "3ca1e1707f47e375f525f2862deba0fef9bd75e95299d029612560a9382a8aee"),
    ("bow", "Strings/Cello Section/spic/spic_F2_v1_RR2.wav", 297674, "5dec541489fa59fe92e3ed2eecf0a001a123f9303e835cb137e2025f84cfaabc"),
    ("bow", "Strings/Cello Section/spic/spic_G1_v1_RR1.wav", 567434, "62ad206529cfa2ea5630042f2d23f6442afd1f008435a2c5e79f1b8bc924d3ec"),
    ("bow", "Strings/Cello Section/spic/spic_G1_v1_RR2.wav", 495434, "455fac92edf6c972c06b9c4e2c99987274bc3c2ccf4b1ea937ab914dea45e891"),
    ("cello", "Strings/Cello Section/susvib/susvib_A2_v1_1.wav", 2336738, "c97a003184fdcb153d6b6c0bae8d82a90592a1b04b06bd7caaeda8b9776d5284"),
    ("cello", "Strings/Cello Section/susvib/susvib_B1_v1_1.wav", 2372492, "4f95c087c4b8d87ee591e9d39c3c9caf085c6f1b9125eac3ca9e4e637da628ee"),
    ("cello", "Strings/Cello Section/susvib/susvib_B3_v1_1.wav", 1690082, "bd25d66c1c4e73f5827bf3b931244e51ec8388594d8004529a762be81258097f"),
    ("cello", "Strings/Cello Section/susvib/susvib_C1_v1_1.wav", 2347376, "abdcea431f384e135c469b0f3e4ac2a437f282f521dc5bcbe22abc221536e8de"),
    ("cello", "Strings/Cello Section/susvib/susvib_C3_v1_1.wav", 2444174, "a614ee7ca821b44660236e47b89620cf914ec6ad27a99bc0d9764f47dbe512e1"),
    ("cello", "Strings/Cello Section/susvib/susvib_D2_v1_1.wav", 2550956, "e8640dec9febc6e39fcf06b19d2c95a85d5ff8c38f13c9879e69f551eaf38ab8"),
    ("cello", "Strings/Cello Section/susvib/susvib_E1_v1_1.wav", 2468348, "de31a61b02d4e1d5a79b8bc432b0f35fe2e434290ad34402cc0f2dd7dc278cde"),
    ("cello", "Strings/Cello Section/susvib/susvib_E3_v1_1.wav", 2456672, "d2f961e30bf64021cf4acbd88e0e7a1fd1840943ae78c62a711bcce3d109216e"),
    ("cello", "Strings/Cello Section/susvib/susvib_F2_v1_1.wav", 2186012, "162054eab4ba118924f8f8986cf1b17ccfd65211d1945743ffbae30b4953f901"),
    ("cello", "Strings/Cello Section/susvib/susvib_G1_v1_1.wav", 2161700, "9e5d24e8e28d6c7f650f9bb2b33d43c13e341a8bd33124c64e23881378b181ba"),
    ("cello", "Strings/Cello Section/susvib/susvib_G3_v1_1.wav", 2431598, "8d658346b8d2054fd534b3222b5d7a23196d22a83a68c3a04ffb76b21853a3db"),
    ("harp", "Strings/Harp/KSHarp_A2_mf.wav", 2007670, "1df9f4d138ca3931fcb458bcdf01304cadf2e5f4eef67bbc17b0e42c0e60fce6"),
    ("harp", "Strings/Harp/KSHarp_A4_mf.wav", 2143618, "3665f3975cad4a33f46784aa4f896f4b4319ba2b7831e892d975bc38c9f09f23"),
    ("harp", "Strings/Harp/KSHarp_C3_mf.wav", 1586172, "e5d232771704e140959819de8cf2a3e0ba49d021ca77354c42664ce4fce6d9f3"),
    ("harp", "Strings/Harp/KSHarp_D2_mf.wav", 1741118, "b9cbdc08e43fc0b28ac70246df991cb390f5cbd7f31519b3cc7f70d283b70566"),
    ("harp", "Strings/Harp/KSHarp_D4_mf.wav", 1921690, "ebfde8aab4411019e37e3426f4dd88d6a52a38c2d0261d7f10ec63d8ff584dc7"),
    ("harp", "Strings/Harp/KSHarp_E3_mf.wav", 2461138, "aafa9d41ec0f77da8f2891055af8b3f9557e0ba1f1df93d53ae6e1fda07afae5"),
    ("harp", "Strings/Harp/KSHarp_G3_mf.wav", 1806874, "62600eb1b37bc2829ca65351f7ca7e506c9ae472abd5bea0765a8b8fa7df2772"),
    ("hit", "Percussion/BDrumNewhit_v2_rr1_Sum.wav", 281616, "56827fe9b55f282a0db851e242bc24660d339a0e358b182966aea047240c1136"),
    ("hit", "Percussion/BDrumNewhit_v4_rr1_Sum.wav", 539748, "7d8603e6802b51bc5acd3f73275f8e6408c7f2ccdd36d1a55b27e74034101589"),
    ("hit", "Percussion/Claves1_Hit_v1_rr1_Sum.wav", 199848, "569812aca160bf35d71ac16e678f5528b2093ece086300cd97a0064e17d23f20"),
    ("hit", "Percussion/LogDrumLo_MedM_v1_rr1_Sum.wav", 198684, "cb77b9a6e7fc560d03b45102632ee0be5d08158cb03f59d63dd6fd2c4443ba4f"),
    ("keys", "Keys/Upright Nr1/UR1_C1_pp_RR1.wav", 1331494, "d87f1dbcd78214add28deca01df6c513176a894a7509b02c30b62be055fad22d"),
    ("keys", "Keys/Upright Nr1/UR1_C2_pp_RR1.wav", 1866674, "965d05d098e65226bfebbfff2951aa649d527c4a90545e6437e8ced9d703de08"),
    ("keys", "Keys/Upright Nr1/UR1_C3_pp_RR1.wav", 1252962, "2fbe80d44b96c24980762eb805594cff6b84a5b4ed06ddfed70a8f8c692b856f"),
    ("keys", "Keys/Upright Nr1/UR1_C4_pp_RR1.wav", 1948154, "0354bf405b644eb16b0d1223e304de93b4abef4e2191c552665563784d40f1ea"),
    ("keys", "Keys/Upright Nr1/UR1_C5_pp_RR1.wav", 1573878, "e0d5353f67afe55e4d6d49253651f2a8aa0c456603f538175e103769e1e1e73c"),
    ("keys", "Keys/Upright Nr1/UR1_G1_pp_RR1.wav", 1363468, "64182f26bf0896f0945b89d104562f9f8241cbcae448ce80f03e787cbae9c960"),
    ("keys", "Keys/Upright Nr1/UR1_G2_pp_RR1.wav", 2302416, "3ac70e5610a9fd33e0b5512fdd29a29e2d4abeecea7edda53644cab5a16a6aa8"),
    ("keys", "Keys/Upright Nr1/UR1_G3_pp_RR1.wav", 1805230, "328f35968d8c52f854baae364529e41d4b1eeffc3c42de6fefe506617ddb4e88"),
    ("keys", "Keys/Upright Nr1/UR1_G4_pp_RR1.wav", 1840722, "23c25a7d2757a0aaca9292b6e9a9197223fd34a946dc4fa19883fda1f7bed9a2"),
    ("keys", "Keys/Upright Nr1/UR1_G5_pp_RR1.wav", 1531990, "6006fc831f64d3f459825d58d5a51474ba77d59a009bd8282788abb410f7c174"),
    ("pizz", "Strings/Cello Section/pizzT/pizzT_A2_v1_RR1.wav", 763418, "3ef328e9c07e58797bb65831edef89b1fc946013a736826b6e380776c91b1f83"),
    ("pizz", "Strings/Cello Section/pizzT/pizzT_B1_v1_RR1.wav", 890366, "33bbfc9664e8536e8931fba5c53ab4e06abeb6f75fc3b6186bcdb159d6000604"),
    ("pizz", "Strings/Cello Section/pizzT/pizzT_C1_v1_RR1.wav", 829634, "9032689650e38cb7a967616d15f3434bd52865637200e785bf89c3a1a88b29ce"),
    ("pizz", "Strings/Cello Section/pizzT/pizzT_D2_v1_RR1.wav", 723014, "434925e6b7d154cfa7c17e89ccc8e4a126e01a970cabee22fe09a9fb0e462bb6"),
    ("pizz", "Strings/Cello Section/pizzT/pizzT_E1_v1_RR1.wav", 842720, "9fed783345f57619ccc7ac1eff282c4e5ec6ff30b7b935ee96da204efb6b6c59"),
    ("pizz", "Strings/Cello Section/pizzT/pizzT_F2_v1_RR1.wav", 662600, "ff44e135372083b7c7989fc741c2ebc97bf91f11c5ba7d3c99bcf2c967f6c4e8"),
    ("pizz", "Strings/Cello Section/pizzT/pizzT_G1_v1_RR1.wav", 852008, "4bfeddd80e7dd07d71f627d16b7458231c6b14118b8b8b3fe039ba8b73d88236"),
    ("trem", "Strings/Cello Section/trem/trem_A2_v1_1.wav", 1999418, "30824d7a9448a5ec21e261e5ba051190bf68fa295d9e4b0c6ee2550496a6af3d"),
    ("trem", "Strings/Cello Section/trem/trem_B1_v1_1.wav", 2057552, "1265edc8da69832f63a2bc3953488a48d4812478084e4d0b0c6c5fa45a3d6304"),
    ("trem", "Strings/Cello Section/trem/trem_D2_v1_1.wav", 1837130, "eedd9f86e01a16828982ebb543eb3e0321f48b02f7ab987909dbd8ea81c6ac4f"),
    ("trem", "Strings/Cello Section/trem/trem_E1_v1_1.wav", 2504834, "7c02541eb00c008c155fc9dc69fe22bc463c5557a03f1a7ce606fe84385ba48d"),
    ("trem", "Strings/Cello Section/trem/trem_F2_v1_1.wav", 1857944, "4dc64fd269ed7e86c5db56e99b5e6291c15e8d3b39876d064eee07e5be08cad2"),
    ("trem", "Strings/Cello Section/trem/trem_G1_v1_1.wav", 1989578, "e920881183482db9b77de7e7bdc6d1c68e4952254bfbc915ce9811aa576e366f"),
    ("vln", "Strings/Violin Section/susVib/VlnEns_susVib_A2_v1.wav", 1979216, "5b3ff9f991642a6dc2fdad56a7d94f581077d2c4082cc1ed89156737716ff22c"),
    ("vln", "Strings/Violin Section/susVib/VlnEns_susVib_A3_v1.wav", 1890316, "72817a53dfd2eb61eca94658c14e1cab6017629ca2f27bab8e394c6675bfaad7"),
    ("vln", "Strings/Violin Section/susVib/VlnEns_susVib_B2_v1.wav", 2314360, "1a873970a86da78ed8c9aa068303958496c34eee6fa94fcab39d499dbdfb7826"),
    ("vln", "Strings/Violin Section/susVib/VlnEns_susVib_B4_v1.wav", 2056964, "ec4cea41ac77f251bf5f4158fe9cbeeae13755e3785106e505808de18fdddc0d"),
    ("vln", "Strings/Violin Section/susVib/VlnEns_susVib_C4_v1.wav", 2063320, "c07edd5b2119fa1da2207aba996961b50dd616f69bbcf2300ab271bc6c16239f"),
    ("vln", "Strings/Violin Section/susVib/VlnEns_susVib_D3_v1.wav", 2061808, "583e660bc5daa4e094aef5fc014fbb92751040be8741ed7a16847306a1fe0a99"),
    ("vln", "Strings/Violin Section/susVib/VlnEns_susVib_E4_v1.wav", 2315540, "787fb4bcfb47d5c88ee1573c8db15f32d345386301be4a8eea6a825847413ae2"),
    ("vln", "Strings/Violin Section/susVib/VlnEns_susVib_F#3_v1.wav", 1585612, "8dc13d197373f0d1fe1b0744de57796800bde372906d3667398c55d473a383ea"),
    ("vln", "Strings/Violin Section/susVib/VlnEns_susVib_G2_v1.wav", 2341712, "feb96c5064fbef43087c495d61a9cab9f70ff1be5b22905147c1f86d5f89547c"),
    ("vln", "Strings/Violin Section/susVib/VlnEns_susVib_G4_v1.wav", 2330236, "ed2a89cf254432d2af073699fa43ebfa16cfbc5552c7fc964a184fc434eaaa39"),
]


def install(item, directory, verify_only):
    section, remote, size, digest = item
    dest = directory / section / Path(remote).name
    if dest.is_file():
        if dest.stat().st_size == size and hashlib.sha256(dest.read_bytes()).hexdigest() == digest:
            return
        raise ValueError(f"Unexpected contents in {dest}. Move it aside before downloading.")
    if verify_only:
        raise FileNotFoundError(str(dest))
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        try:
            with urlopen(ROOT + quote(remote), timeout=45) as response:
                data = response.read(size + 1)
            if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Checksum mismatch for {remote}")
            break
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    with NamedTemporaryFile(dir=dest.parent, suffix=".tmp", delete=False) as f:
        temp = Path(f.name)
        f.write(data)
    try:
        temp.replace(dest)
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("assets/orch"))
    parser.add_argument("--verify-only", action="store_true", help="Never use the network")
    args = parser.parse_args()
    try:
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(lambda item: install(item, args.out, args.verify_only), FILES))
    except (OSError, ValueError) as exc:
        sys.exit(f"Instrument bank incomplete. {exc}")
    print(f"Verified {len(FILES)} samples in {args.out}")


if __name__ == "__main__":
    main()
