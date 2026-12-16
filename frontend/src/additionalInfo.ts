import type { AdditionalClaim, AdditionalInfo, AdditionalPolicy, AdditionalProduct, ClauseSource, HandoffInfo } from './types';

export function normalizeAdditionalInfo(raw: unknown): AdditionalInfo[] {
  if (!raw) return [];
  if (Array.isArray(raw)) {
    if (looksLikePolicies(raw)) return policyInfo(raw);
    if (raw.some((item) => Boolean(item) && typeof item === 'object' && looksLikeClaim(item as Record<string, unknown>))) {
      return claimInfo(raw);
    }
    return productInfo(raw, inferProductTitle(raw));
  }
  if (typeof raw !== 'object') return [];

  const record = raw as Record<string, unknown>;
  const result: AdditionalInfo[] = [];
  const wrappedSources = record.clause_sources ?? record.sources;
  const wrappedProducts = record.plan_items ?? record.candidate_products ?? record.candidates_products;
  const wrappedPolicies = record.policies ?? record.policy_items;
  const wrappedClaims = record.claims ?? record.claim_records;
  const wrappedHandoff = record.handoff;

  // 一个回复可能同时包含保单、理赔卡片与条款引用，不能互相覆盖。
  if (wrappedSources) result.push(...sourceInfo(wrappedSources));
  if (wrappedProducts) {
    result.push(...productInfo(wrappedProducts, record.plan_items ? '推荐方案产品' : '候选产品'));
  }
  if (wrappedPolicies) result.push(...policyInfo(wrappedPolicies));
  if (wrappedClaims) result.push(...claimInfo(wrappedClaims));
  if (wrappedHandoff && typeof wrappedHandoff === 'object') {
    result.push({ type: 'handoff', handoff: wrappedHandoff as HandoffInfo });
  }
  if (result.length > 0) return result;

  if (looksLikePolicy(record)) {
    return policyInfo([record]);
  }

  return sourceInfo(record);
}

function sourceInfo(raw: unknown): AdditionalInfo[] {
  const sources = normalizeSources(raw);
  return sources.length ? [{ type: 'clause_sources', sources }] : [];
}

function productInfo(raw: unknown, title: string): AdditionalInfo[] {
  const products = normalizeProducts(raw);
  return products.length ? [{ type: 'products', title, products }] : [];
}

function policyInfo(raw: unknown): AdditionalInfo[] {
  const policies = normalizePolicies(raw);
  return policies.length ? [{ type: 'policies', title: '保单信息', policies }] : [];
}

function claimInfo(raw: unknown): AdditionalInfo[] {
  const claims = normalizeClaims(raw);
  return claims.length ? [{ type: 'claims', title: '理赔记录', claims }] : [];
}

function normalizeClaims(raw: unknown): AdditionalClaim[] {
  const entries = Array.isArray(raw)
    ? raw
    : raw && typeof raw === 'object'
      ? Object.values(raw as Record<string, unknown>)
      : [];
  return entries.filter((item): item is AdditionalClaim =>
    Boolean(item) && typeof item === 'object' && looksLikeClaim(item as Record<string, unknown>),
  );
}

function looksLikeClaim(record: Record<string, unknown>): boolean {
  return Boolean(
    record.claim_number || record.claim_type || record.status_message ||
    record.status || record.submitted_at,
  );
}

function normalizeSources(raw: unknown): ClauseSource[] {
  const entries: Array<[string | undefined, unknown]> = Array.isArray(raw)
    ? raw.map((item) => [undefined, item])
    : Object.entries(raw as Record<string, unknown>);
  return entries
    .filter((entry): entry is [string | undefined, Record<string, unknown>] =>
      Boolean(entry[1]) && typeof entry[1] === 'object',
    )
    .map(([sourceId, item]) => ({
      ...item,
      source_id: String(item.source_id ?? sourceId ?? ''),
    }))
    .filter((item) => item.source_id);
}

function normalizeProducts(raw: unknown): AdditionalProduct[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter((item): item is AdditionalProduct => Boolean(item) && typeof item === 'object');
}

function normalizePolicies(raw: unknown): AdditionalPolicy[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter((item): item is AdditionalPolicy =>
    Boolean(item) && typeof item === 'object' && looksLikePolicy(item as Record<string, unknown>),
  );
}

function looksLikePolicies(items: unknown[]): boolean {
  return items.some((item) =>
    Boolean(item) && typeof item === 'object' && looksLikePolicy(item as Record<string, unknown>),
  );
}

function looksLikePolicy(record: Record<string, unknown>): boolean {
  return Boolean(record.policy_number || record.effective_at || record.coverage_snapshot || record.policy_snapshot);
}

function inferProductTitle(items: unknown[]): string {
  const first = items.find((item) => Boolean(item) && typeof item === 'object') as
    | Record<string, unknown>
    | undefined;
  return first?.product_id ? '推荐方案产品' : '候选产品';
}

export function attachInfoToLastAssistantMessage<T extends { role: string; additionalInfo?: AdditionalInfo[] }>(
  messages: T[],
  info: AdditionalInfo[],
): T[] {
  if (info.length === 0) return messages;
  for (let index = messages.length - 1; index >= 0; index -= 1) {
    if (messages[index].role === 'assistant') {
      const next = [...messages];
      next[index] = {
        ...messages[index],
        additionalInfo: [...(messages[index].additionalInfo ?? []), ...info],
      };
      return next;
    }
  }
  return messages;
}
