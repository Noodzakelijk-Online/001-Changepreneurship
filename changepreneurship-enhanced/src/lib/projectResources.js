const RESOURCE_HOSTS = new Set(['docs.google.com', 'drive.google.com', 'sites.google.com', 'github.com']);

export function isResourceLink(value) {
  try {
    if (typeof value !== 'string' || value.length > 2048
      || Array.from(value).some(character => character.charCodeAt(0) <= 0x20 || character.charCodeAt(0) === 0x7f)) return false;
    const url = new URL(value);
    return url.protocol === 'https:' && RESOURCE_HOSTS.has(url.hostname)
      && !url.username && !url.password && (!url.port || url.port === '443');
  } catch {
    return false;
  }
}

export function isResourceCatalogue(data) {
  return Array.isArray(data?.resources) && data.resources.length > 0 && data.resources.length <= 100
    && new Set(data.resources.map(item => item?.id)).size === data.resources.length
    && data.resources.every(item => item
      && ['id', 'title', 'description', 'category', 'kind'].every(field => typeof item[field] === 'string' && item[field].trim())
      && ['current', 'archive'].includes(item.status)
      && isResourceLink(item.url));
}

export function filterResources(resources, { query = '', category = '', status = 'current', locale = 'en' } = {}) {
  const needle = query.trim().toLocaleLowerCase(locale === 'nl' ? 'nl' : 'en');
  return resources.filter(item => item.status === status
    && (!category || (locale === 'nl' ? item.category_nl || item.category : item.category) === category)
    && (!needle || [item.title, item.title_en, item.description, item.description_en,
      item.category, item.category_nl, item.kind].filter(Boolean)
      .join(' ').toLocaleLowerCase(locale === 'nl' ? 'nl' : 'en').includes(needle)));
}
