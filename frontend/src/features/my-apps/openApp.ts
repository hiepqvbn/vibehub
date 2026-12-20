import { api } from '../../api/client'

export async function openApp(id: number): Promise<string> {
  const tab = window.open('about:blank', '_blank')
  if (tab) tab.opener = null
  try {
    const launch = await api.openConnection(id)
    if (!tab || tab.closed) return launch.url
    const link = tab.document.createElement('a')
    link.href = launch.url
    link.rel = 'noreferrer'
    tab.document.body.append(link)
    link.click()
    return ''
  } catch (failure) {
    tab?.close()
    throw failure
  }
}
