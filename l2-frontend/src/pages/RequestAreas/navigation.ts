import type Router from 'vue-router';

import { MenuItem } from '@/types/menu';

const enabled = process.env.VUE_APP_REQUEST_AREAS === 'on';

const pages = [
  {
    original: '/ui/request-creation',
    path: '/ui/request-creation-areas',
    name: 'request_creation_areas',
    title: 'Создание заявок по областям',
    component: () => import('./Create.vue'),
  },
  {
    original: '/ui/requests-fill',
    path: '/ui/requests-fill-areas',
    name: 'requests_fill_areas',
    title: 'Заполнение заявок по областям',
    component: () => import('./Fill.vue'),
  },
];

export function registerAreaRoutes(router: Router) {
  if (!enabled) return;
  pages.forEach(({
    original, path, name, title, component,
  }) => {
    const source = router.getRoutes().find(row => row.path === original);
    if (!source?.meta?.groups) return;
    router.addRoute({
      path, name, component, meta: { ...source.meta, title },
    });
  });
}

// Preserve all server-side visibility decisions and leave the Vuex menu unchanged.
export function withAreaButtons(buttons: MenuItem[]): MenuItem[] {
  if (!enabled) return buttons;
  const result: MenuItem[] = [];
  buttons.forEach((button) => {
    result.push(button);
    if (!('url' in button)) return;
    const page = pages.find(row => row.original === button.url);
    if (page && !buttons.some(item => 'url' in item && item.url === page.path)) {
      result.push({ ...button, title: page.title, url: page.path });
    }
  });
  return result;
}
