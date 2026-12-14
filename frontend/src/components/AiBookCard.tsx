import type { AiBook } from "../lib/types";

const STORE_GROUPS = [
  { key: "ru", label: "Русские магазины" },
  { key: "intl", label: "Зарубежные" },
  { key: "catalog", label: "Каталог" },
] as const;

export default function AiBookCard({ book, index, onOpen }: { book: AiBook; index: number; onOpen(id: number): void }) {
  const original = [book.title_original, book.author_original].filter(Boolean).join(" · ");
  return (
    <article className="ai-card" style={{ "--i": index } as React.CSSProperties}>
      <h3>
        {book.book_id ? <button className="ghost link" onClick={() => onOpen(book.book_id!)}>{book.title}</button> : book.title}
      </h3>
      <div className="muted">{book.author.split(";").join(", ")}</div>
      {original && original !== [book.title, book.author].join(" · ") && (
        <div className="muted original">{original}</div>
      )}
      <div className="chips">
        {[...book.genres.slice(0, 3), ...book.tropes.slice(0, 3)].map((t) => (
          <span className="chip" key={t}>{t}</span>
        ))}
      </div>
      {book.description && <p>{book.description}</p>}
      {STORE_GROUPS.map(({ key, label }) => {
        const items = book.stores.filter((s) => (s.region ?? "ru") === key);
        if (!items.length) return null;
        return (
          <div className="stores" key={key}>
            <span className="store-label">{label}</span>
            {items.map((s) => (
              <a key={s.url} href={s.url} target="_blank" rel="noopener noreferrer">
                {s.name}{s.kind === "ebook" ? " · e-book" : ""}
              </a>
            ))}
          </div>
        );
      })}
    </article>
  );
}
