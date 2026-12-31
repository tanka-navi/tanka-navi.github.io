"""「値札の裁判」のせりふを、役ごとの手本の声で演じ分ける（VoxCPM2、Apache-2.0）。

使い方: python scripts/reel/act.py <モデルのフォルダ> <出力フォルダ> <種> [種…]
手本の声（voices/<役>.flac）は、実在の人のまねではなく、年れいと声の低さの説明だけから作ったもの。
種を変えて何度か演じさせ、聞き取り・手本との近さ・声の高さを測って一番よいものを <場面>_<番号>.wav にして court.py に渡す。
お米の回で選んだ演技は voices/court/ に残してある。
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
# 場面_番号, 役, 演じ方, 読み（聞きまちがえた言葉はかなに直してある）
SCRIPT = [
    ("hook_0", "judge", "厳しく一喝する、大きな声", "被告！"),
    ("hook_1", "judge", "厳しく、声を張って呼び上げる", "六千九百八十円の、おこめ！"),
    ("charge_0", "judge", "stern and loud, slow, clear pronunciation", "罪名は、高すぎざい、だ！"),
    ("accuse_0", "small", "得意げに、いやみっぽく、早口で", "ぼくは、二千五百九十円！有罪ですよね！？"),
    ("object_0", "big", "shouting an objection loudly, clear", "いぎ、あり！"),
    ("object_1", "big", "firm and confident", "いちキロあたりで、比べて！"),
    ("confess_0", "small", "急に自信をなくし、動揺した小さな声で", "えっ…、五百十八円…。"),
    ("reply_0", "big", "静かに、余裕の笑みを浮かべて", "私は、二百九十一円。"),
    ("verdict_0", "judge", "低く、静かに、重く", "判決。"),
    ("verdict_1", "judge", "高らかに、力いっぱい宣言する", "無罪！"),
    ("gag_0", "judge", "まじめな顔のまま、小声で、少し照れて", "なお、被告は、私が、買って帰る。"),
    ("site_0", "nar", "soft and calm, clear pronunciation", "さいやすねは、プロフィールの、たんかナビで！"),
    ("cta_0", "nar", "にこやかに、親しみをこめて", "これからも最安値を追求していきます。いいねと、フォローしてね！"),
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
            torch.manual_seed(seed * 100 + 7)
            # max_len がないと、話し終わらずに長くのびることがある
            wav = m.generate(text=f"({how}){text}", reference_wav_path=str(HERE / "voices" / f"{who}.flac"), cfg_value=2.0, inference_timesteps=10,
                             max_len=int(14 + len(text) * 2.2), retry_badcase=False)
            sf.write(out / f"{key}_{seed}.wav", wav, m.tts_model.sample_rate)
    return 0


if __name__ == "__main__":
    sys.exit(main())
