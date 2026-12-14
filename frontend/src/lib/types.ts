export type Status = "read" | "reading" | "dropped" | "planned";

export const STATUSES: Record<Status, string> = {
  read: "Прочитано",
  reading: "Читаю",
  dropped: "Брошено",
  planned: "В планах",
};

export interface Me {
  id: number;
  username: string;
  email: string;
  is_admin: boolean;
  display_name: string | null;
  bio: string | null;
  avatar: string | null;
  created_at: string;
}

export interface UserStats {
  read: number;
  reading: number;
  dropped: number;
  planned: number;
  favorites: number;
  rated: number;
  average_rating: number | null;
}

export interface Book {
  id: number;
  title: string;
  author: string;
  title_original?: string | null;
  author_original?: string | null;
  is_favorite: boolean;
  status: Status | null;
  rating: number | null;
}

export interface Tag {
  id: number;
  name: string;
  score: number;
  my_vote: number;
}

export interface BookDetail extends Book {
  description: string;
  genres: string[];
  tropes: string[];
  store_url: string;
  goodreads_url: string;
  tags: Tag[];
}

export interface Page<T> {
  items: T[];
  total: number;
  offset: number;
  limit: number;
}

export interface Recommendation {
  id: number;
  query: string;
  source: string;
  answer: string;
  created_at: string;
  items: { book: Book; reason: string; stores: Store[] }[];
}

export interface Store {
  name: string;
  url: string;
  kind: "paper" | "ebook" | "catalog";
  region?: "ru" | "intl" | "catalog";
}

export interface AiBook {
  book_id?: number | null;
  title: string;
  author: string;
  title_original?: string | null;
  author_original?: string | null;
  genres: string[];
  tropes: string[];
  description: string;
  stores: Store[];
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  payload: { intent?: string; recommendations?: AiBook[]; matched?: unknown; source?: string } | null;
  created_at: string;
}

export interface ChatSession {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatSessionDetail extends ChatSession {
  messages: ChatMessage[];
}
