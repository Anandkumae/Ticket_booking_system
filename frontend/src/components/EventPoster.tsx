import { useEffect, useState, type ReactNode } from "react";

interface EventPosterProps {
  imageUrl?: string;
  alt?: string;
  children?: ReactNode;
  className?: string;
  tag?: ReactNode;
  height?: string;
}

export function EventPoster({
  imageUrl,
  alt,
  children,
  className,
  tag,
  height = "300px",
}: EventPosterProps) {
  const [imageFailed, setImageFailed] = useState(false);

  useEffect(() => {
    setImageFailed(false);
  }, [imageUrl]);

  return (
    <div
      className={`event-poster ${className ?? ""}`}
      style={{ height }}
    >
      {imageUrl && !imageFailed ? (
        <img src={imageUrl} alt={alt ?? "Event poster"} onError={() => setImageFailed(true)} />
      ) : (
        <div className="event-poster-placeholder">{children}</div>
      )}
      <div className="event-poster-overlay" />
      {tag && <div className="event-poster-tag">{tag}</div>}
    </div>
  );
}