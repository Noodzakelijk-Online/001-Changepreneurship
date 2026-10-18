export function filterResources(resources, { query = '', category = '', status = 'current' } = {}) {
  const needle = query.trim().toLocaleLowerCase('nl');
  return resources.filter(item => item.status === status
    && (!category || item.category === category)
    && (!needle || `${item.title} ${item.description} ${item.category} ${item.kind}`.toLocaleLowerCase('nl').includes(needle)));
}

// Defence in depth: the server owns both authorization and URL validation.
export function isResourceLink(url) {
  try {
    if (typeof url !== 'string' || url.length > 2048) return false;
    const parsed = new URL(url);
    return parsed.protocol === 'https:' && !parsed.username && !parsed.password
      && (!parsed.port || parsed.port === '443')
      && !Array.from(url).some(char => char.charCodeAt(0) <= 32 || char.charCodeAt(0) === 127)
      && ['docs.google.com', 'drive.google.com', 'sites.google.com', 'github.com', 'manus.im',
        'changepreneurship.onrender.com', 'changepreneurship.noodzakelijkonline.chatgpt.site'].includes(parsed.hostname);
  } catch { return false; }
}

export function isResourceCatalogue(data) {
  return Array.isArray(data?.resources) && data.resources.length <= 100
    && new Set(data.resources.map(item => item?.id)).size === data.resources.length
    && data.resources.every(item => item && ['id', 'title', 'description', 'category', 'kind'].every(
      field => typeof item[field] === 'string' && item[field].trim().length > 0,
    ) && ['current', 'archive'].includes(item.status) && isResourceLink(item.url));
}
