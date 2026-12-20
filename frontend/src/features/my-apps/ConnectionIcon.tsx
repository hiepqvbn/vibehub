import { Box, Heart, Images, Play, Wallet, Wrench, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import type { InstanceCardData, InstanceIcon } from '../../api/contracts'
import { CategoryGlyph } from '../catalog/AppCard'

export const connectionGlyphs: Partial<Record<InstanceIcon, LucideIcon>> = {
  box: Box, heart: Heart, wallet: Wallet, photos: Images, video: Play, tools: Wrench,
}

export function ConnectionIcon({ app }: {
  app: Pick<InstanceCardData, 'display_name' | 'icon' | 'color' | 'catalog_icon_url' | 'catalog_icon'>
}) {
  const [broken, setBroken] = useState<string>()
  const Glyph = connectionGlyphs[app.icon]
  const initials = app.display_name.trim().split(/\s+/).slice(0, 2).map(part => Array.from(part)[0]).join('').toLocaleUpperCase() || 'A'
  const catalog = app.icon === 'catalog'
  return (
    <span className={`connection-icon connection-color-${app.color}`} aria-hidden="true">
      {catalog && app.catalog_icon_url && app.catalog_icon_url !== broken
        ? <img src={app.catalog_icon_url} alt="" loading="lazy" referrerPolicy="no-referrer"
            onError={() => setBroken(app.catalog_icon_url ?? undefined)} />
        : catalog && app.catalog_icon ? <CategoryGlyph icon={app.catalog_icon} size={25} />
        : Glyph ? <Glyph size={25} /> : initials}
    </span>
  )
}
