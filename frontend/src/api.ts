export type Option = {id: number | string; label: string; category?: string}
export type FilterKey = 'regions' | 'places' | 'periods' | 'types' | 'materials' | 'sources' | 'sites' | 'builders' | 'publications'
export type Meta = {filters: Record<FilterKey, Option[]>; counts: Record<string,number>; rows: number}
export type Structure = {
  structure_id: number; structure_name: string; site_id: number; site_name: string; state_country: string
  type_id: number; type_name: string; category: string; builder_id: number | null; builder_name: string | null
  construction_year: number | null; year_certainty: string; period_name: string | null; summary: string | null
  image_key: string | null; renovated_from: number | null; citation_count: number; condition: string | null
}
export type Citation = {title: string; publisher?: string; url: string}
export type Evidence = Citation & {evidence_id?: number; topic: string; observation: string; status?: string}
export type Inscription = {record_id: number; structure_id: number | null; language: string | null; script: string | null; summary: string; verification_status: string; linked_to?: string}
export type Stage = Pick<Structure,'structure_id'|'structure_name'|'construction_year'|'year_certainty'|'builder_name'|'renovated_from'|'summary'|'citation_count'> & {citations: Citation[]}
export type Detail = Structure & {
 materials: {material_id: number; material_name: string}[]; sources: {source_id: number; source_name: string}[]
 features: {feature_no: number; feature_name: string; feature_type: string; description: string}[]
 references: {ref_id: number; title: string; author: string; relevance_note: string}[]
 inscriptions: Inscription[]; timeline: Stage[]; evidence: Evidence[]; site_evidence: Evidence[]
}
export type Site = {site_id: number; site_name: string; state_country: string; period_name: string | null; site_type: string; plan_description: string | null; structure_count: number; overview: string | null; structure_names: string[]}
export type SiteDetail = Omit<Site, 'plan_description'|'structure_count'|'overview'|'structure_names'> & {latitude: number|null;longitude: number|null;plans: {plan_id:number;layout_type:string;orientation:string|null;has_citadel:boolean|null;description:string|null}[];structures: Structure[];evidence: Evidence[];inscriptions: Inscription[]}
export type User = {username: string; role: 'admin'|'editor'}
export type Review = {
 evidence: (Evidence & {structure_name: string; structure_id: number; evidence_id: number})[];
 inscriptions: Inscription[];
 uncited: Pick<Structure,'structure_id'|'structure_name'|'site_name'>[]
}
export type Audit = {audit_id:number; actor:string; table_name:string; operation:string; changed_at:string; label:string}
export type Insight = Record<'period'|'type'|'region', {label:string;count:number}[]>

export class RequestError extends Error {
  constructor(message: string, public status: number, public issues: {field:string;message:string}[]) {super(message)}
}
export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch('/api' + path, {
    ...options, headers: {'Content-Type': 'application/json','X-Vastu-Request': '1', ...options.headers},
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new RequestError(typeof body.detail === 'string' ? body.detail : 'Could not load the atlas. Please try again.', response.status, body.issues ?? [])
  }
  return response.json()
}
export function dateLabel(year: number | null, certainty?: string) {
  if (year == null) return certainty && /^(?:Early )?\d{3,4}s$/i.test(certainty) ? certainty : 'Exact year unrecorded'
  return Math.abs(year).toLocaleString('en-IN') + (year < 0 ? ' BCE' : ' CE')
}
export function imageFor(record: Structure) {
  if (record.image_key === 'hero') return 'hero-photo'
  if (record.image_key) return record.image_key
  return record.type_name.includes('Stepwell') ? 'stepwell' : record.type_name.includes('Drainage') ? 'harappan' : 'tank'
}

