import { env } from '../env';

const health = { status: 'ok', service: 'heloyu-api', version: '0.1.0' };

test('the app API client calls the configured API URL', async () => {
  // The client binds the global fetch when created, so spy before loading the module.
  const fetchMock = jest
    .spyOn(globalThis, 'fetch')
    .mockResolvedValue({ ok: true, status: 200, json: async () => health } as Response);
  let api!: typeof import('../api').api;
  jest.isolateModules(() => {
    api = jest.requireActual<typeof import('../api')>('../api').api;
  });

  await expect(api.getHealth()).resolves.toEqual(health);
  expect(fetchMock).toHaveBeenCalledWith(
    `${env.apiUrl}/health`,
    expect.objectContaining({ headers: { Accept: 'application/json' } }),
  );
  fetchMock.mockRestore();
});
