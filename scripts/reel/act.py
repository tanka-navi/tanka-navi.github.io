"""「値札の裁判」のせりふを、役ごとの手本の声で演じ分ける（VoxCPM2、Apache-2.0）。

使い方: python scripts/reel/act.py <モデルのフォルダ> <出力フォルダ> <種> [種…]
手本の声（voices/<役>.flac）は、実在の人のまねではなく、年れいと声の低さの説明だけから作ったもの。
種を変えて何度か演じさせ、聞き取り・手本との近さ・声の高さを測って一番よいものを <場面>_<番号>.wav にして court.py に渡す（速さの変更や音の圧縮はかけない。声がざらつく）。案内は VOICEVOX の小夜/SAYO。
お米の回で選んだ演技は voices/court/ に残してある。
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
# 場面, 役, 演じ方, 読み。続けて言うせりふは1本で演じさせ、split_take.py で2つに分ける（短い1語だけだと声がざらつく）。
# 漢字と数字だけの短い文は中国語読みに引っぱられるので、かなで書く。
SCRIPT = [
    ("hook", "judge", "energetic, strong and lively, crisp clear articulation", "ひこく！ろくせん、きゅうひゃく、はちじゅうえん！"),
    ("charge", "judge", "energetic, strong and lively, crisp clear articulation", "罪名は、高すぎざいだ！"),
    ("verdict", "judge", "energetic and powerful, triumphant shout at the end", "判決！無罪！"),
    ("gag", "judge", "cheerful, energetic and proud, loud and lively", "なお被告は、私が買って帰る！"),
    ("accuse", "small", "smug and teasing, lively, natural conversation", "僕は二千五百九十円だから、そっちの値段は有罪ですよね？"),
    ("confess", "small", "stammering, nervous, timid and shaken", "ぼ、ぼく…、五百十八円…"),
    ("object", "big", "strong direct objection, loud, crisp clear articulation", "異議あり！！一キロあたりで比べて！"),
    ("reply", "big", "calm, confident and dignified, smooth", "私は、二百九十一円。"),
]


def main() -> int:
    import soundfile as sf
    import torch
    from voxcpm import VoxCPM

    model, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    m = VoxCPM.from_pretrained(model, load_denoiser=False, optimize=False, device="cpu")
    for seed in map(int, sys.argv[3:]):
        for key, who, how, text in SCRIPT:
            torch.manual_seed(seed * 31 + 5)
            # max_len がないと、話し終わらずに長くのびることがある
            wav = m.generate(text=f"({how}){text}", reference_wav_path=str(HERE / "voices" / f"{who}.flac"), cfg_value=2.0, inference_timesteps=20,
                             max_len=int(16 + len(text) * 1.8), retry_badcase=False)
            sf.write(out / f"{key}_{seed}.wav", wav, m.tts_model.sample_rate)
    return 0


if __name__ == "__main__":
    sys.exit(main())
