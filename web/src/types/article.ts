export type Sentiment = "긍정" | "중립" | "부정";
export type SentimentFilter = "전체" | Sentiment;
export type SourceFilter = "전체 출처" | "GeekNews" | "TechCrunch AI";

export interface Article {
  id: string;
  dedup_key: string;
  title: string;
  summary_lines: string[];
  summary_text: string;
  source_name: string;
  source_url: string;
  published_at: string; // ISO 8601 string normalized from Firestore Timestamp
  created_at?: string;
  sentiment: Sentiment;
  matched_keywords: string[];
  thumbnail_url: string | null;
  ai_model: string;
}
