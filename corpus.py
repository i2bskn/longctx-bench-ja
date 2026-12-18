"""Synthetic Japanese business-minutes corpus used as the haystack."""
import random

DEPTS = ["営業部", "経理部", "総務部", "開発部", "人事部", "物流課", "広報室", "購買部", "情報システム課", "法務課"]
PEOPLE = ["佐藤", "鈴木", "高橋", "田中", "伊藤", "渡辺", "山本", "中村", "小林", "加藤", "吉田", "山田", "松本", "井上", "木村"]
CLIENTS = ["東和商事", "三栄物産", "丸信工業", "青葉システム", "大和精機", "朝日化成", "光陽電機", "西浜運輸"]
ITEMS = ["見積書", "請求書", "発注書", "納品書", "稟議書", "議事録", "作業報告書", "提案資料"]
TOPICS = ["在庫の棚卸し", "新人研修", "会議室の予約ルール", "テレワーク規程", "年末の大掃除", "防災訓練",
          "複合機のリース更新", "ウェブサイトの改修", "名刺の発注", "交通費の申請方法", "共有フォルダの整理", "採用面接の日程"]
MONTHS = list(range(1, 13))

TEMPLATES = [
    "{dept}の{p1}さんから、{topic}について進捗の報告があった。",
    "{client}向けの{item}は{m}月{d}日までに{p1}さんが作成する。",
    "{topic}の件は、次回の定例で{dept}が改めて案を出すことになった。",
    "{p1}さんより、{item}の書式を統一したいとの提案があり、{p2}さんが叩き台を用意する。",
    "{dept}の残業時間は先月比で{n}時間減少したと報告された。",
    "{client}との打ち合わせは{m}月{d}日の{h}時から行う予定である。",
    "{topic}に関するアンケートの回答率は{pct}%だった。",
    "{p1}さんが{dept}から{dept2}へ異動することが共有された。",
    "{item}の承認フローを見直し、承認者を{n}名から{n2}名に減らす案が出た。",
    "{dept}では{topic}の担当を{p1}さんと{p2}さんの二人体制にする。",
    "{client}からの問い合わせ件数は今月{n3}件で、前月とほぼ同水準である。",
    "{topic}の費用は概算で{yen}万円と見込まれている。",
    "{p1}さんから、{item}の保管期限を確認してほしいとの依頼があった。",
    "次回の全体会議は{m}月{d}日に第{room}会議室で開催する。",
    "{dept}の備品購入については、{yen}万円を上限として{p2}さんが手配する。",
    "{topic}について、{dept2}から追加の要望が{n}件寄せられている。",
    "{client}への{item}の送付が遅れている件は、{p1}さんが先方に連絡済みである。",
    "{p2}さんより、{topic}のスケジュールを{n}週間後ろ倒しにしたいとの相談があった。",
    "{dept}の共有カレンダーに{topic}の予定を登録するよう周知した。",
    "{item}の電子化について、{dept2}で試行を始めることが決まった。",
    "特に異論はなく、{topic}の方針はこのまま進めることで合意した。",
    "{p1}さんが{m}月{d}日から{n}日間の休暇を取得する予定である。",
    "{client}との契約内容について、{dept}の{p2}さんが条項の確認を進めている。",
    "{topic}の進め方について、{p1}さんと{p2}さんの意見が分かれたため、持ち帰りとした。",
]

def sentence(rng):
    t = rng.choice(TEMPLATES)
    d1, d2 = rng.sample(DEPTS, 2)
    p1, p2 = rng.sample(PEOPLE, 2)
    return t.format(
        dept=d1, dept2=d2, p1=p1, p2=p2, client=rng.choice(CLIENTS), item=rng.choice(ITEMS),
        topic=rng.choice(TOPICS), m=rng.choice(MONTHS), d=rng.randint(1, 28), h=rng.randint(9, 17),
        n=rng.randint(2, 9), n2=rng.randint(1, 3), n3=rng.randint(10, 300), pct=rng.randint(30, 95),
        yen=rng.randint(3, 200), room=rng.randint(1, 6),
    )


def haystack(n_sent, seed):
    rng = random.Random(seed)
    sents, i = [], 0
    while len(sents) < n_sent:
        if i % 12 == 0:
            sents.append(f"\n■ 第{i // 12 + 1}回 定例会議 議事録\n")
        sents.append(sentence(rng))
        i += 1
    return sents
