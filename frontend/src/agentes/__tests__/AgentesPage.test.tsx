import { describe, it, expect, vi, beforeAll, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import i18n from '@/shared/i18n'
import {
  useListarApiV1AgentesGet,
  usePublicarApiV1AgentesPost,
  useVersionarApiV1AgentesAgenteIdVersionesPost,
  useRevisarApiV1AgentesAgenteIdRevisarPost,
  useSuspenderApiV1AgentesAgenteIdSuspenderPost,
  useReactivarApiV1AgentesAgenteIdReactivarPost,
  useRetirarApiV1AgentesAgenteIdRetirarPost,
  useSubirHojaApiV1AgentesAgenteIdIndiceHojaPost,
  useVerIndiceApiV1AgentesAgenteIdIndiceGet,
  useGuionApiV1AgentesGuionGet,
  useTokensDelGuionApiV1AgentesTokensGet,
  useEmitirTokenDelGuionApiV1AgentesTokensPost,
  useRevocarTokenDelGuionApiV1AgentesTokensTokenIdDelete,
  useProponerPromptApiV1AgentesProponerPromptPost,
  useCambiarRegistroApiV1AgentesAgenteIdRegistroPost,
} from '@/shared/api/generated/agentes/agentes'
import { AgentesPage } from '../AgentesPage'

/**
 * #172 — la pantalla de los agentes de unidad.
 *
 * **Los botones salen de `acciones_permitidas`**: si la pantalla decidiera por el rol, la
 * autorización estaría escrita dos veces. Y lo que exige el servidor —la declaración, el motivo de
 * una suspensión— se pide **antes** de mandar.
 */

// La organización elegida en el panel. Vacía, como la ve quien no puede listar organizaciones.
const organizacion = { elegida: '' }
vi.mock('@/shared/organizacion/useOrganizacionElegida', () => ({
  useOrganizacionElegida: () => ({ organizaciones: [], elegida: organizacion.elegida, elegir: vi.fn(), hayVarias: false }),
}))

// La dirección de la plataforma sale de `apiBaseUrl`, una constante de módulo que se fija al importar:
// `vi.stubEnv('VITE_API_URL', …)` llegaría tarde, y el test dependería de si el equipo tiene un
// `frontend/.env` (la instalación lo genera). Se fija aquí, con el valor que cada test necesita.
const plataforma = { apiBaseUrl: '' }
vi.mock('@/shared/api/client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/shared/api/client')>()),
  get apiBaseUrl() {
    return plataforma.apiBaseUrl
  },
}))

vi.mock('@/shared/api/generated/agentes/agentes', () => ({
  useListarApiV1AgentesGet: vi.fn(),
  usePublicarApiV1AgentesPost: vi.fn(),
  useVersionarApiV1AgentesAgenteIdVersionesPost: vi.fn(),
  useRevisarApiV1AgentesAgenteIdRevisarPost: vi.fn(),
  useSuspenderApiV1AgentesAgenteIdSuspenderPost: vi.fn(),
  useReactivarApiV1AgentesAgenteIdReactivarPost: vi.fn(),
  useRetirarApiV1AgentesAgenteIdRetirarPost: vi.fn(),
  useSubirHojaApiV1AgentesAgenteIdIndiceHojaPost: vi.fn(),
  useVerIndiceApiV1AgentesAgenteIdIndiceGet: vi.fn(),
  useGuionApiV1AgentesGuionGet: vi.fn(),
  useTokensDelGuionApiV1AgentesTokensGet: vi.fn(),
  useEmitirTokenDelGuionApiV1AgentesTokensPost: vi.fn(),
  useRevocarTokenDelGuionApiV1AgentesTokensTokenIdDelete: vi.fn(),
  useProponerPromptApiV1AgentesProponerPromptPost: vi.fn(),
  useCambiarRegistroApiV1AgentesAgenteIdRegistroPost: vi.fn(),
}))

function version(extra: Record<string, unknown> = {}) {
  return {
    version: 1,
    estado: 'registrada',
    prompt: 'Eres el asistente de contratación.',
    carpeta_url: 'https://drive.google.com/drive/folders/abc',
    finalidad: 'Orientar sobre el contrato menor',
    responsable: 'Jefatura de Contratación',
    colectivo: 'organizacion',
    grupos: [],
    revision_prevista_en: '2027-04-01',
    revision_vencida: false,
    presupuesto_documentos: 5,
    adjunto: 'no',
    lengua_respuesta: 'pregunta',
    datos_consulta: [],
    indicaciones: null,
    reservas: [],
    autoria_prompt: 'persona',
    declarada_en: '2026-10-02T10:00:00Z',
    revisada_en: null,
    revision_resultado: null,
    revision_nota: null,
    motivo_suspension: null,
    acciones_permitidas: ['versionar', 'revisar', 'suspender', 'retirar'],
    ...extra,
  }
}

function indice(extra: Record<string, unknown> = {}) {
  return {
    fichas: 0,
    actualizado_en: null,
    origen: null,
    sin_actualizar: false,
    documentos_en_carpeta: null,
    faltan: null,
    desfasadas: 0,
    ...extra,
  }
}

function agente(extra: Record<string, unknown> = {}, v: Record<string, unknown> = {}) {
  return {
    id: 'a1',
    nombre: 'Contratación menor',
    unidad: 'Servicio de Contratación',
    es_mio: false,
    indice: indice(),
    modo_registro: 'validacion',
    version: version(v),
    ...extra,
  }
}

const mutaciones = {
  publicar: vi.fn(),
  versionar: vi.fn(),
  revisar: vi.fn(),
  suspender: vi.fn(),
  reactivar: vi.fn(),
  retirar: vi.fn(),
  subirHoja: vi.fn(),
  emitirToken: vi.fn(),
  revocarToken: vi.fn(),
  proponer: vi.fn(),
  cambiarRegistro: vi.fn(),
}

function montar(agentes = [agente()], gruposDelIdp = true) {
  vi.mocked(useListarApiV1AgentesGet).mockReturnValue({
    data: { agentes, grupos_del_idp: gruposDelIdp },
    isLoading: false,
  } as never)
  vi.mocked(usePublicarApiV1AgentesPost).mockReturnValue({ mutate: mutaciones.publicar, isPending: false } as never)
  vi.mocked(useVersionarApiV1AgentesAgenteIdVersionesPost).mockReturnValue({ mutate: mutaciones.versionar, isPending: false } as never)
  vi.mocked(useRevisarApiV1AgentesAgenteIdRevisarPost).mockReturnValue({ mutate: mutaciones.revisar, isPending: false } as never)
  vi.mocked(useSuspenderApiV1AgentesAgenteIdSuspenderPost).mockReturnValue({ mutate: mutaciones.suspender, isPending: false } as never)
  vi.mocked(useReactivarApiV1AgentesAgenteIdReactivarPost).mockReturnValue({ mutate: mutaciones.reactivar, isPending: false } as never)
  vi.mocked(useRetirarApiV1AgentesAgenteIdRetirarPost).mockReturnValue({ mutate: mutaciones.retirar, isPending: false } as never)
  vi.mocked(useSubirHojaApiV1AgentesAgenteIdIndiceHojaPost).mockReturnValue({ mutate: mutaciones.subirHoja, isPending: false } as never)
  vi.mocked(useVerIndiceApiV1AgentesAgenteIdIndiceGet).mockReturnValue({ data: FICHAS, isLoading: false } as never)
  vi.mocked(useGuionApiV1AgentesGuionGet).mockReturnValue({
    data: { version: 'indice-v1', sha256: 'abcdef0123456789', codigo: 'function actualizarIndice() {}', manifiesto: '{}' },
    isLoading: false,
  } as never)
  vi.mocked(useTokensDelGuionApiV1AgentesTokensGet).mockReturnValue({
    data: [{ id: 't1', nombre: 'Guion · Contratación', prefijo: 'abcd1234', creado_en: '2026-10-01T10:00:00Z', ultimo_uso_en: null }],
    isLoading: false,
  } as never)
  vi.mocked(useEmitirTokenDelGuionApiV1AgentesTokensPost).mockReturnValue({ mutate: mutaciones.emitirToken, isPending: false } as never)
  vi.mocked(useRevocarTokenDelGuionApiV1AgentesTokensTokenIdDelete).mockReturnValue({ mutate: mutaciones.revocarToken, isPending: false } as never)
  vi.mocked(useProponerPromptApiV1AgentesProponerPromptPost).mockReturnValue({ mutate: mutaciones.proponer, isPending: false } as never)
  vi.mocked(useCambiarRegistroApiV1AgentesAgenteIdRegistroPost).mockReturnValue({ mutate: mutaciones.cambiarRegistro, isPending: false } as never)

  return render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <AgentesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const FICHAS = [
  {
    url: 'https://drive.google.com/file/d/1',
    titulo: 'Instrucción de contrato menor',
    resumen: 'Trata del contrato menor.',
    vigente: true,
    revision_prevista_en: null,
    metadatos: {},
    version_prompt_resumen: null,
    modelo_resumen: null,
    updated_at: '2026-10-02T10:00:00Z',
  },
  {
    url: 'https://drive.google.com/file/d/2',
    titulo: 'Guía de viajes de 2019',
    resumen: 'Trata de viajes.',
    vigente: false,
    revision_prevista_en: null,
    metadatos: {},
    version_prompt_resumen: null,
    modelo_resumen: null,
    updated_at: '2026-10-02T10:00:00Z',
  },
]

function rellenar(campos: Record<string, string>) {
  for (const [etiqueta, valor] of Object.entries(campos)) {
    fireEvent.change(screen.getByLabelText(etiqueta), { target: { value: valor } })
  }
}

const DECLARACION = {
  Nombre: 'Control interno',
  Unidad: 'Servicio de Control Interno',
  Finalidad: 'Responder sobre el plan de control',
  Responsable: 'Jefatura de Control Interno',
  Prompt: 'Eres el asistente de control interno.',
  'Carpeta de documentos': 'https://drive.google.com/drive/folders/xyz',
  'Fecha de revisión prevista': '2027-06-30',
}

beforeAll(async () => {
  await i18n.changeLanguage('es')
})

beforeEach(() => {
  organizacion.elegida = ''
  Object.values(mutaciones).forEach((m) => m.mockClear())
})

describe('#172 — los botones salen de acciones_permitidas', () => {
  it('ofrece exactamente las acciones que manda el servidor', () => {
    montar([agente({}, { acciones_permitidas: ['versionar', 'retirar'] })])
    const ficha = screen.getByTestId('agente')
    expect(within(ficha).getByRole('button', { name: 'Nueva versión' })).toBeInTheDocument()
    expect(within(ficha).getByRole('button', { name: 'Retirar' })).toBeInTheDocument()
    expect(within(ficha).queryByRole('button', { name: 'Suspender' })).not.toBeInTheDocument()
    expect(within(ficha).queryByRole('button', { name: 'Revisar' })).not.toBeInTheDocument()
  })

  it('un agente retirado no ofrece nada', () => {
    montar([agente({}, { estado: 'retirada', acciones_permitidas: [] })])
    expect(within(screen.getByTestId('agente')).queryAllByRole('button')).toHaveLength(0)
  })
})

describe('#172 — publicar exige la declaración', () => {
  it('manda la declaración completa con el colectivo de toda la organización', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))

    await waitFor(() => expect(mutaciones.publicar).toHaveBeenCalledTimes(1))
    expect(mutaciones.publicar.mock.calls[0][0].data).toEqual({
      nombre: 'Control interno',
      unidad: 'Servicio de Control Interno',
      finalidad: 'Responder sobre el plan de control',
      responsable: 'Jefatura de Control Interno',
      prompt: 'Eres el asistente de control interno.',
      carpeta_url: 'https://drive.google.com/drive/folders/xyz',
      colectivo: 'organizacion',
      grupos: [],
      revision_prevista_en: '2027-06-30',
      presupuesto_documentos: 5,
      adjunto: 'no',
      lengua_respuesta: 'pregunta',
      datos_consulta: [],
      indicaciones: null,
      reservas: [],
      autoria_prompt: 'persona',
    })
  })

  it('#218 — declara el adjunto en tres niveles y la lengua de la respuesta', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.change(screen.getByLabelText('Documento adjunto'), { target: { value: 'opcional' } })
    fireEvent.change(screen.getByLabelText('Lengua de la respuesta'), { target: { value: 'es' } })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))

    await waitFor(() => expect(mutaciones.publicar).toHaveBeenCalledTimes(1))
    expect(mutaciones.publicar.mock.calls[0][0].data).toMatchObject({ adjunto: 'opcional', lengua_respuesta: 'es' })
  })

  it('el presupuesto de documentos se declara, y fuera de 1 a 10 no se manda', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar({ ...DECLARACION, 'Documentos por consulta': '12' })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))

    expect(await screen.findByText('Entre 1 y 10 documentos.')).toBeInTheDocument()
    expect(mutaciones.publicar).not.toHaveBeenCalled()
  })

  it('por grupos, manda la lista separada por comas', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.click(screen.getByLabelText('Unos grupos del proveedor de identidad'))
    rellenar({ Grupos: 'PDI, PTGAS' })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))

    await waitFor(() => expect(mutaciones.publicar).toHaveBeenCalledTimes(1))
    expect(mutaciones.publicar.mock.calls[0][0].data.colectivo).toBe('grupos')
    expect(mutaciones.publicar.mock.calls[0][0].data.grupos).toEqual(['PDI', 'PTGAS'])
  })

  it('sin fecha de revisión no manda nada', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    const { 'Fecha de revisión prevista': _, ...sinFecha } = DECLARACION
    rellenar(sinFecha)
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))

    expect(await screen.findByText('Indica cuándo se volverá a revisar.')).toBeInTheDocument()
    expect(mutaciones.publicar).not.toHaveBeenCalled()
  })

  it('una carpeta que no es https no se manda', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar({ ...DECLARACION, 'Carpeta de documentos': 'C:\\carpeta' })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))

    expect(await screen.findByText(/https/)).toBeInTheDocument()
    expect(mutaciones.publicar).not.toHaveBeenCalled()
  })

  it('avisa de que sin SAML no llegan grupos', () => {
    montar([], false)
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    expect(screen.getByTestId('aviso-sin-grupos')).toBeInTheDocument()
  })
})

describe('#172 — suspender pide el motivo antes de mandar', () => {
  it('no manda sin motivo y lo manda con él', () => {
    montar()
    fireEvent.click(screen.getByRole('button', { name: 'Suspender' }))
    const confirmar = screen.getByRole('button', { name: 'Confirmar la suspensión' })
    expect(confirmar).toBeDisabled()

    rellenar({ 'Motivo de la suspensión': 'cita un criterio de 2019' })
    fireEvent.click(confirmar)
    expect(mutaciones.suspender).toHaveBeenCalledWith(
      { agenteId: 'a1', data: { motivo: 'cita un criterio de 2019' } },
      expect.anything(),
    )
  })
})

describe('#172 — lo que la ficha dice', () => {
  it('una revisión vencida se ve, y el agente sigue ahí', () => {
    montar([agente({}, { revision_vencida: true })])
    expect(screen.getByTestId('revision-vencida')).toBeInTheDocument()
  })

  it('un agente suspendido dice por qué', () => {
    montar([agente({}, { estado: 'suspendida', motivo_suspension: 'anexo superado', acciones_permitidas: ['reactivar'] })])
    expect(screen.getByText(/anexo superado/)).toBeInTheDocument()
  })

  it('reactivado, el motivo de la suspensión ya no se enseña como si siguiera suspendido', () => {
    // Lo destapó la verificación en navegador: el motivo se conserva en la base como historia.
    montar([agente({}, { estado: 'registrada', motivo_suspension: 'anexo superado' })])
    expect(screen.queryByText(/anexo superado/)).not.toBeInTheDocument()
  })

  it('revisar manda el resultado elegido', () => {
    montar()
    fireEvent.click(screen.getByRole('button', { name: 'Revisar' }))
    fireEvent.change(screen.getByLabelText('Resultado'), { target: { value: 'correcciones' } })
    rellenar({ Nota: 'falta el anexo III' })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar la revisión' }))
    expect(mutaciones.revisar).toHaveBeenCalledWith(
      { agenteId: 'a1', data: { resultado: 'correcciones', nota: 'falta el anexo III' } },
      expect.anything(),
    )
  })
})

describe('#173 — el índice', () => {
  it('la ficha dice cuántas fichas tiene su índice', () => {
    montar([agente({ indice: indice({ fichas: 12, origen: 'hoja', actualizado_en: '2026-10-02T06:00:00Z' }) })])
    expect(within(screen.getByTestId('agente')).getByText(/12 fichas/)).toBeInTheDocument()
  })

  it('cargar el índice sube la hoja elegida y enseña el informe', () => {
    mutaciones.subirHoja.mockImplementation((_vars, opciones) =>
      opciones.onSuccess({ nuevas: 2, actualizadas: 1, sin_cambios: 3, retiradas: 1 }),
    )
    montar([agente({}, { acciones_permitidas: ['versionar', 'cargar_indice', 'retirar'] })])
    fireEvent.click(screen.getByRole('button', { name: 'Actualización del índice' }))

    const hoja = new File(['url;titulo;resumen'], 'indice.csv', { type: 'text/csv' })
    fireEvent.change(screen.getByLabelText('Hoja del índice'), { target: { files: [hoja] } })

    expect(mutaciones.subirHoja).toHaveBeenCalledWith(
      { agenteId: 'a1', data: { file: hoja } },
      expect.anything(),
    )
    expect(screen.getByTestId('informe-de-carga')).toHaveTextContent('2 nuevas')
    expect(screen.getByTestId('informe-de-carga')).toHaveTextContent('1 retirada')
  })

  it('sin la acción, no se ofrece cargar', () => {
    montar([agente({}, { acciones_permitidas: ['revisar'] })])
    expect(screen.queryByRole('button', { name: 'Actualización del índice' })).not.toBeInTheDocument()
  })

  it('ver el índice lista las fichas y marca las no vigentes', () => {
    montar([agente({ indice: indice({ fichas: 2 }) })])
    fireEvent.click(screen.getByRole('button', { name: 'Ver el índice' }))
    const lista = screen.getByTestId('indice')
    expect(within(lista).getByRole('link', { name: 'Instrucción de contrato menor' })).toHaveAttribute(
      'href',
      'https://drive.google.com/file/d/1',
    )
    expect(within(lista).getByText('No vigente')).toBeInTheDocument()
  })
})

describe('#175, #218 — el adjunto y la lengua, en la ficha', () => {
  it('dice si se adjunta un documento', () => {
    montar([agente({}, { adjunto: 'obligatorio' })])
    expect(within(screen.getByTestId('agente')).getByText('Siempre adjunta un documento')).toBeInTheDocument()
  })

  it('dice en qué lengua se responde', () => {
    montar([agente({}, { lengua_respuesta: 'ca' })])
    expect(within(screen.getByTestId('agente')).getByTestId('lengua-respuesta')).toHaveTextContent('Siempre en valenciano')
  })
})

describe('La organización elegida (2026-10-03)', () => {
  it('quien no pertenece a una sola publica en la elegida en el panel', async () => {
    organizacion.elegida = 'org-1'
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))
    await waitFor(() => expect(mutaciones.publicar).toHaveBeenCalledTimes(1))
    expect(mutaciones.publicar.mock.calls[0][0].params).toEqual({ organizacion_id: 'org-1' })
  })

  it('sin elegida, no manda nada y vale la suya', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))
    await waitFor(() => expect(mutaciones.publicar).toHaveBeenCalledTimes(1))
    expect(mutaciones.publicar.mock.calls[0][0].params).toBeUndefined()
  })
})

describe('#174 — el índice se mantiene solo', () => {
  it('dice cuándo se actualizó y que lo hace el guion', () => {
    montar([agente({ indice: indice({ fichas: 3, origen: 'guion', actualizado_en: '2026-10-02T06:00:00Z' }) })])
    expect(screen.getByTestId('estado-del-indice')).toHaveTextContent('automáticamente')
  })

  it('sin cargar nunca, lo dice', () => {
    montar([agente()])
    expect(screen.getByTestId('estado-del-indice')).toHaveTextContent('todavía sin índice')
  })

  it('un guion parado, los documentos que faltan y las fichas desfasadas se ven', () => {
    montar([
      agente({
        indice: indice({ fichas: 2, origen: 'guion', actualizado_en: '2026-09-01T06:00:00Z', sin_actualizar: true, documentos_en_carpeta: 5, faltan: 3, desfasadas: 1 }),
      }),
    ])
    expect(screen.getByTestId('indice-sin-actualizar')).toBeInTheDocument()
    expect(screen.getByTestId('faltan-documentos')).toHaveTextContent('3')
    expect(screen.getByTestId('fichas-desfasadas')).toHaveTextContent('1')
  })

  it('la actualización automática da el identificador del agente y la dirección de la plataforma', () => {
    plataforma.apiBaseUrl = 'https://plataforma.example.org'
    montar([agente({}, { acciones_permitidas: ['cargar_indice'] })])
    fireEvent.click(screen.getByRole('button', { name: 'Actualización del índice' }))
    expect(screen.getByTestId('agente-id')).toHaveTextContent('a1')
    expect(screen.getByTestId('plataforma-url')).toHaveTextContent('https://plataforma.example.org')
  })

  it('sin dirección configurada, la de la plataforma es la del propio origen', () => {
    plataforma.apiBaseUrl = ''
    montar([agente({}, { acciones_permitidas: ['cargar_indice'] })])
    fireEvent.click(screen.getByRole('button', { name: 'Actualización del índice' }))
    expect(screen.getByTestId('plataforma-url')).toHaveTextContent(window.location.origin)
  })

  it('enseña el guion con su versión y su huella', () => {
    montar([agente({}, { acciones_permitidas: ['cargar_indice'] })])
    fireEvent.click(screen.getByRole('button', { name: 'Actualización del índice' }))
    fireEvent.click(screen.getByRole('button', { name: 'Ver el guion' }))
    expect(screen.getByTestId('codigo-del-guion')).toHaveValue('function actualizarIndice() {}')
    expect(screen.getByText(/indice-v1/)).toBeInTheDocument()
  })

  it('emite el token del guion y lo enseña una sola vez', () => {
    mutaciones.emitirToken.mockImplementation((_vars, opciones) =>
      opciones.onSuccess({ id: 't2', nombre: 'Guion · Contratación menor', prefijo: 'ffff', creado_en: '2026-10-03T10:00:00Z', ultimo_uso_en: null, token: 'pat_ffff_secreto' }),
    )
    montar([agente({}, { acciones_permitidas: ['cargar_indice'] })])
    fireEvent.click(screen.getByRole('button', { name: 'Actualización del índice' }))
    fireEvent.click(screen.getByRole('button', { name: 'Emitir un token para el guion' }))
    expect(mutaciones.emitirToken.mock.calls[0][0]).toEqual({ data: { nombre: 'Guion · Contratación menor' } })
    expect(screen.getByTestId('token-emitido')).toHaveValue('pat_ffff_secreto')
  })

  it('los tokens del guion se pueden revocar', () => {
    montar([agente({}, { acciones_permitidas: ['cargar_indice'] })])
    fireEvent.click(screen.getByRole('button', { name: 'Actualización del índice' }))
    fireEvent.click(screen.getByRole('button', { name: 'Revocar' }))
    expect(mutaciones.revocarToken.mock.calls[0][0]).toEqual({ tokenId: 't1' })
  })
})

describe('#213 — el asistente que propone el prompt', () => {
  it('propone a partir de la descripción y de lo ya declarado, y la propuesta va al campo', () => {
    mutaciones.proponer.mockImplementation((_vars, opciones) =>
      opciones.onSuccess({ prompt: 'Eres el asistente de control interno.', modelo_usado: 'gemini', version: 'propuesta-prompt-v1' }),
    )
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar({ Nombre: 'Control interno', Unidad: 'Servicio de Control Interno', Finalidad: 'Responder sobre el plan de control' })
    fireEvent.click(screen.getByRole('button', { name: 'Redactar con ayuda de IA' }))
    rellenar({ 'Describe para qué quieres el agente': 'Que oriente sobre el plan anual de control interno.' })
    fireEvent.click(screen.getByRole('button', { name: 'Proponer un prompt' }))

    const datos = mutaciones.proponer.mock.calls[0][0].data
    expect(datos).toMatchObject({
      descripcion: 'Que oriente sobre el plan anual de control interno.',
      nombre: 'Control interno',
      unidad: 'Servicio de Control Interno',
      finalidad: 'Responder sobre el plan de control',
      colectivo: 'organizacion',
      adjunto: 'no',
      lengua_respuesta: 'pregunta',
      lengua: 'es',
    })
    expect(screen.getByLabelText('Prompt')).toHaveValue('Eres el asistente de control interno.')
    expect(screen.getByTestId('aviso-propuesta')).toHaveTextContent('gemini')
  })

  it('lo publicado con la propuesta se declara redactado con ayuda de IA', async () => {
    mutaciones.proponer.mockImplementation((_vars, opciones) =>
      opciones.onSuccess({ prompt: 'Eres el asistente de control interno.', modelo_usado: 'gemini', version: 'propuesta-prompt-v1' }),
    )
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.click(screen.getByRole('button', { name: 'Redactar con ayuda de IA' }))
    rellenar({ 'Describe para qué quieres el agente': 'Que oriente sobre el plan anual de control interno.' })
    fireEvent.click(screen.getByRole('button', { name: 'Proponer un prompt' }))
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))

    await waitFor(() => expect(mutaciones.publicar).toHaveBeenCalledTimes(1))
    expect(mutaciones.publicar.mock.calls[0][0].data.autoria_prompt).toBe('ia')
  })

  it('sin descripción no se puede pedir', () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    fireEvent.click(screen.getByRole('button', { name: 'Redactar con ayuda de IA' }))
    expect(screen.getByRole('button', { name: 'Proponer un prompt' })).toBeDisabled()
  })

  it('si no hay modelo, dice por qué', () => {
    mutaciones.proponer.mockImplementation((_vars, opciones) =>
      opciones.onError({ response: { data: { detail: { code: 'SERVICE_UNAVAILABLE', message: 'No hay modelo para redactar la propuesta (nivel 1).' } } } }),
    )
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    fireEvent.click(screen.getByRole('button', { name: 'Redactar con ayuda de IA' }))
    rellenar({ 'Describe para qué quieres el agente': 'Que oriente sobre el plan anual de control interno.' })
    fireEvent.click(screen.getByRole('button', { name: 'Proponer un prompt' }))
    expect(screen.getByTestId('fallo-propuesta')).toHaveTextContent('No hay modelo')
  })

  it('la ficha de un agente cuyo prompt se redactó con IA lo dice', () => {
    montar([agente({}, { autoria_prompt: 'ia' })])
    expect(within(screen.getByTestId('agente')).getByTestId('autoria-ia')).toBeInTheDocument()
  })
})

describe('#216 — qué se guarda de sus conversaciones', () => {
  it('la ficha dice el modo, y el botón dice a cuál pasa', () => {
    montar([agente({}, { acciones_permitidas: ['cambiar_registro'] })])
    const ficha = screen.getByTestId('agente')
    expect(within(ficha).getByTestId('modo-registro').textContent).toContain('En validación')
    fireEvent.click(within(ficha).getByRole('button', { name: 'Pasar a sólo incidencias' }))
    expect(mutaciones.cambiarRegistro).toHaveBeenCalledWith(
      { agenteId: 'a1', data: { modo: 'incidencias' } },
      expect.anything(),
    )
  })

  it('en incidencias ofrece volver a validación', () => {
    montar([agente({ modo_registro: 'incidencias' }, { acciones_permitidas: ['cambiar_registro'] })])
    const ficha = screen.getByTestId('agente')
    expect(within(ficha).getByTestId('modo-registro').textContent).toContain('Sólo incidencias')
    fireEvent.click(within(ficha).getByRole('button', { name: 'Volver a validación' }))
    expect(mutaciones.cambiarRegistro).toHaveBeenCalledWith(
      { agenteId: 'a1', data: { modo: 'validacion' } },
      expect.anything(),
    )
  })

  it('sin la acción, no hay botón: lo decide el servidor', () => {
    montar([agente({}, { acciones_permitidas: ['versionar'] })])
    expect(within(screen.getByTestId('agente')).queryByRole('button', { name: 'Pasar a sólo incidencias' })).not.toBeInTheDocument()
  })
})

describe('#219 — los datos de la consulta, al publicar', () => {
  it('se declaran: una lista y un código por prefijo ligado a una columna del índice', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.click(screen.getByRole('button', { name: 'Añadir un dato' }))
    fireEvent.click(screen.getByRole('button', { name: 'Añadir un dato' }))
    const [primero, segundo] = [screen.getByTestId('dato-0'), screen.getByTestId('dato-1')]
    fireEvent.change(within(primero).getByLabelText('Etiqueta'), { target: { value: 'Tipo de contrato' } })
    fireEvent.change(within(primero).getByLabelText('Tipo'), { target: { value: 'opciones' } })
    fireEvent.change(within(primero).getByLabelText('Opciones, separadas por comas'), { target: { value: 'Obras, Servicios ,Suministros' } })
    fireEvent.click(within(primero).getByLabelText('Obligatorio'))
    fireEvent.change(within(primero).getByLabelText('Columna del índice (opcional)'), { target: { value: 'Tipo de contrato' } })
    fireEvent.change(within(segundo).getByLabelText('Etiqueta'), { target: { value: 'Código CPV' } })
    fireEvent.click(within(segundo).getByLabelText('Casa por el principio (códigos como el CPV)'))
    fireEvent.change(screen.getByLabelText('Indicaciones para quien pregunta'), { target: { value: 'Indica el tipo y el CPV.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))

    await waitFor(() => expect(mutaciones.publicar).toHaveBeenCalledTimes(1))
    const datos = mutaciones.publicar.mock.calls[0][0].data
    expect(datos.datos_consulta).toEqual([
      { etiqueta: 'Tipo de contrato', tipo: 'opciones', ayuda: null, opciones: ['Obras', 'Servicios', 'Suministros'], obligatorio: true, columna: 'Tipo de contrato', prefijo: false },
      { etiqueta: 'Código CPV', tipo: 'texto', ayuda: null, opciones: [], obligatorio: false, columna: null, prefijo: true },
    ])
    expect(datos.indicaciones).toBe('Indica el tipo y el CPV.')
  })

  it('una lista con una sola opción no se manda', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.click(screen.getByRole('button', { name: 'Añadir un dato' }))
    const dato = screen.getByTestId('dato-0')
    fireEvent.change(within(dato).getByLabelText('Etiqueta'), { target: { value: 'Tipo de contrato' } })
    fireEvent.change(within(dato).getByLabelText('Tipo'), { target: { value: 'opciones' } })
    fireEvent.change(within(dato).getByLabelText('Opciones, separadas por comas'), { target: { value: 'Obras' } })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))
    expect(await within(dato).findByText('Una lista lleva al menos dos opciones.')).toBeInTheDocument()
    expect(mutaciones.publicar).not.toHaveBeenCalled()
  })

  it('la ficha dice qué datos pide', () => {
    montar([
      agente({}, {
        datos_consulta: [
          { clave: 'tipo_de_contrato', etiqueta: 'Tipo de contrato', tipo: 'opciones', opciones: ['Obras', 'Servicios'], obligatorio: true, ayuda: null, columna: null, prefijo: false },
          { clave: 'codigo_cpv', etiqueta: 'Código CPV', tipo: 'texto', opciones: [], obligatorio: false, ayuda: null, columna: null, prefijo: true },
        ],
      }),
    ])
    expect(screen.getByTestId('datos-consulta')).toHaveTextContent('Tipo de contrato (obligatorio) · Código CPV')
  })

  it('al versionar se conservan los datos declarados', async () => {
    montar([
      agente({}, {
        acciones_permitidas: ['versionar'],
        datos_consulta: [
          { clave: 'codigo_cpv', etiqueta: 'Código CPV', tipo: 'texto', opciones: [], obligatorio: true, ayuda: 'Ocho cifras', columna: 'CPV', prefijo: true },
        ],
      }),
    ])
    fireEvent.click(screen.getByRole('button', { name: 'Nueva versión' }))
    expect(within(screen.getByTestId('dato-0')).getByLabelText('Etiqueta')).toHaveValue('Código CPV')
    expect(within(screen.getByTestId('dato-0')).getByLabelText('Columna del índice (opcional)')).toHaveValue('CPV')
  })
})

describe('#217 — la calidad, en la ficha', () => {
  it('quien puede verla ve los contadores y el botón; quien no, ninguno de los dos', () => {
    montar([
      agente(
        { calidad: { consultas: 12, respuestas_leidas: 9, informes_sin_revisar: 2 } },
        { acciones_permitidas: ['ver_calidad'] },
      ),
    ])
    const ficha = screen.getByTestId('agente')
    expect(within(ficha).getByTestId('contadores-calidad')).toHaveTextContent('Consultas: 12 · respuestas leídas: 9 · informes sin revisar: 2')
    expect(within(ficha).getByRole('button', { name: 'Ver la calidad' })).toBeInTheDocument()
  })

  it('sin la acción ni los contadores, nada', () => {
    montar([agente({ calidad: null }, { acciones_permitidas: ['versionar'] })])
    const ficha = screen.getByTestId('agente')
    expect(within(ficha).queryByTestId('contadores-calidad')).not.toBeInTheDocument()
    expect(within(ficha).queryByRole('button', { name: 'Ver la calidad' })).not.toBeInTheDocument()
  })
})

describe('#228 — las plazas reservadas por capa', () => {
  it('se declaran al publicar', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.change(screen.getByLabelText('Documentos por consulta'), { target: { value: '10' } })
    fireEvent.click(screen.getByRole('button', { name: 'Reservar plazas para una capa' }))
    fireEvent.click(screen.getByRole('button', { name: 'Reservar plazas para una capa' }))
    const [primera, segunda] = [screen.getByTestId('reserva-0'), screen.getByTestId('reserva-1')]
    fireEvent.change(within(primera).getByLabelText('Capa'), { target: { value: ' LCSP ' } })
    fireEvent.change(within(primera).getByLabelText('Plazas'), { target: { value: '2' } })
    fireEvent.change(within(segunda).getByLabelText('Capa'), { target: { value: 'TACRC' } })
    fireEvent.change(within(segunda).getByLabelText('Plazas'), { target: { value: '1' } })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))

    await waitFor(() => expect(mutaciones.publicar).toHaveBeenCalledTimes(1))
    expect(mutaciones.publicar.mock.calls[0][0].data.reservas).toEqual([
      { capa: 'LCSP', plazas: 2 },
      { capa: 'TACRC', plazas: 1 },
    ])
  })

  it('no se mandan si suman más que los documentos por consulta', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.click(screen.getByRole('button', { name: 'Reservar plazas para una capa' }))
    const reserva = screen.getByTestId('reserva-0')
    fireEvent.change(within(reserva).getByLabelText('Capa'), { target: { value: 'LCSP' } })
    fireEvent.change(within(reserva).getByLabelText('Plazas'), { target: { value: '6' } })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))
    expect(await screen.findByText('Las plazas reservadas no pueden sumar más que los documentos por consulta.')).toBeInTheDocument()
    expect(mutaciones.publicar).not.toHaveBeenCalled()
  })

  // Revisión de la PR #229: el servidor compara las capas sin acentos ni signos.
  it.each([
    ['Normativa pròpia', 'Normativa propia'],
    ['Pliego tipo GVA', 'pliego_tipo_gva'],
  ])('«%s» y «%s» son la misma capa', async (una, otra) => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.click(screen.getByRole('button', { name: 'Reservar plazas para una capa' }))
    fireEvent.click(screen.getByRole('button', { name: 'Reservar plazas para una capa' }))
    fireEvent.change(within(screen.getByTestId('reserva-0')).getByLabelText('Capa'), { target: { value: una } })
    fireEvent.change(within(screen.getByTestId('reserva-1')).getByLabelText('Capa'), { target: { value: otra } })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))
    expect(await screen.findByText('Cada capa se reserva una sola vez.')).toBeInTheDocument()
    expect(mutaciones.publicar).not.toHaveBeenCalled()
  })

  it('una capa sólo de signos no vale', async () => {
    montar([])
    fireEvent.click(screen.getByRole('button', { name: 'Publicar un agente' }))
    rellenar(DECLARACION)
    fireEvent.click(screen.getByRole('button', { name: 'Reservar plazas para una capa' }))
    fireEvent.change(within(screen.getByTestId('reserva-0')).getByLabelText('Capa'), { target: { value: '---' } })
    fireEvent.click(screen.getByRole('button', { name: 'Publicar' }))
    expect(await screen.findByText('La capa tiene que tener letras o números.')).toBeInTheDocument()
    expect(mutaciones.publicar).not.toHaveBeenCalled()
  })

  it('la ficha dice qué plazas reserva', () => {
    montar([agente({}, { reservas: [{ capa: 'LCSP', plazas: 2 }, { capa: 'TACRC', plazas: 1 }] })])
    expect(screen.getByTestId('reservas')).toHaveTextContent('LCSP: 2 · TACRC: 1')
  })

  it('al versionar se conservan', () => {
    montar([agente({}, { acciones_permitidas: ['versionar'], reservas: [{ capa: 'LCSP', plazas: 2 }] })])
    fireEvent.click(screen.getByRole('button', { name: 'Nueva versión' }))
    expect(within(screen.getByTestId('reserva-0')).getByLabelText('Capa')).toHaveValue('LCSP')
    expect(within(screen.getByTestId('reserva-0')).getByLabelText('Plazas')).toHaveValue(2)
  })
})
