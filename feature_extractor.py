import re
import json

class FeatureExtractor:
    def __init__(self):
        self.themes = {
            "suspense": ["线索", "死亡", "侦探", "阴谋", "真相", "凶手", "怀疑"],
            "humor": ["笑话", "哈哈", "尴尬", "滑稽", "调侃", "幽默", "喷饭"],
            "tragedy": ["眼泪", "失去", "告别", "痛苦", "绝望", "悲伤", "离去"]
        }
        self.positive_words = ["希望", "光明", "喜悦", "幸福", "温暖", "胜利", "美好"]
        self.negative_words = ["黑暗", "孤独", "痛苦", "恐惧", "死亡", "失败", "寒冷"]

    def extract(self, content):
        if not content:
            return {}

        total_len = len(content)
        
        # 1. 主题标签
        theme_counts = {}
        for theme, keywords in self.themes.items():
            count = sum(len(re.findall(k, content)) for k in keywords)
            theme_counts[theme] = count / (total_len / 100 + 1) # 密度

        # 2. 情感得分
        pos_count = sum(len(re.findall(w, content)) for w in self.positive_words)
        neg_count = sum(len(re.findall(w, content)) for w in self.negative_words)
        sentiment = (pos_count - neg_count) / (pos_count + neg_count + 1)

        # 3. 风格特征
        sentences = re.split(r'[。！？]', content)
        sentences = [s for s in sentences if s.strip()]
        avg_sentence_len = total_len / len(sentences) if sentences else 0
        
        dialogues = re.findall(r'[“"『](.*?)[”"』]', content)
        dialogue_len = sum(len(d) for d in dialogues)
        dialogue_ratio = dialogue_len / total_len if total_len > 0 else 0

        # 4. 悬念标记
        suspense_end = 1 if re.search(r'[？?]$', content.strip()) or any(content.strip().endswith(w) for w in ["突然", "没想到", "究竟"]) else 0

        return {
            "theme_prefs": theme_counts,
            "sentiment_score": sentiment,
            "style_prefs": {
                "avg_sentence_len": avg_sentence_len,
                "dialogue_ratio": dialogue_ratio
            },
            "suspense_end": suspense_end
        }

extractor = FeatureExtractor()
