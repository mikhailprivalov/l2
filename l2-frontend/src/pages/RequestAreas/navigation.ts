import { MenuItem } from '@/types/menu';

// Only offer an alternative beside an entry the server has already made visible.
export const enabled = process.env.VUE_APP_REQUEST_AREAS === 'on';

export const pages = [
  {
    original: '/ui/request-creation',
    path: '/ui/request-creation-areas',
    name: 'request_creation_areas',
    meta: {
      title: 'Создание заявок по областям',
      groups: ['Создание и исполнение заявок'],
    },
  },
  {
    original: '/ui/requests-fill',
    path: '/ui/requests-fill-areas',
    name: 'requests_fill_areas',
    meta: {
      title: 'Заполнение заявок по областям',
      groups: ['Заполнение заявок'],
    },
  },
];

export function withAreaButtons(buttons: MenuItem[]): MenuItem[] {
  if (!enabled) return buttons;
  const result: MenuItem[] = [];
  buttons.forEach((button) => {
    result.push(button);
    if (!('url' in button)) return;
    const page = pages.find(row => row.original === button.url);
    if (page && !buttons.some(item => 'url' in item && item.url === page.path)) {
      result.push({ ...button, title: page.meta.title, url: page.path });
    }
  });
  return result;
}
