export function formatSkillLabel(skill: string): string {
  if (!skill) return skill;

  return skill
    .replaceAll("_", " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}