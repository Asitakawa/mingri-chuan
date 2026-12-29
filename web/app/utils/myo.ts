import { Braces, Dices, HeartHandshake, Layers, Lightbulb, TextCursorInput } from '@lucide/vue'

export const myoRooms = {
  text: {
    title: '文字整理', icon: TextCursorInput, tone: 'blue',
    description: '拆行、去空行、逐行去重。'
  },
  json: {
    title: 'JSON 格式化', icon: Braces, tone: 'lilac',
    description: '检查、展开或压缩 JSON。'
  },
  draw: {
    title: '随手抽签', icon: Dices, tone: 'peach',
    description: '让河风替你挑一个选项。'
  },
  pairs: {
    title: '河畔翻翻乐', icon: Layers, tone: 'mint',
    description: '翻开卡片，找齐六对河边小物。'
  },
  lights: {
    title: '点亮河岸', icon: Lightbulb, tone: 'gold',
    description: '点亮河岸上的十六盏灯。'
  },
  partner: {
    title: '测测谁是你的老婆/老公', icon: HeartHandshake, tone: 'rose',
    description: '用群友 QQ 昵称玩一局老婆/老公测试。'
  }
} as const

export type MyoRoom = keyof typeof myoRooms
