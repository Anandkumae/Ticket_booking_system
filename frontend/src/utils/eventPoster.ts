const CATEGORY_POSTERS: Record<string, string> = {
  music: "photo-1514525253161-7a46d19cd819",
  conference: "photo-1540575467063-178a50c2df87",
  comedy: "photo-1585699324551-f6c309eedeca",
  sports: "photo-1461896836934-ffe607ba8211",
  food: "photo-1555939594-58d7cb561ad1",
  cultural: "photo-1511818966892-d7d671e672a2",
};

export function getEventPosterUrl(category: string): string {
  const imageId = CATEGORY_POSTERS[category.toLowerCase()] ?? "photo-1492684223066-81342ee5ff30";
  return `https://images.unsplash.com/${imageId}?auto=format&fit=crop&w=1200&q=80`;
}