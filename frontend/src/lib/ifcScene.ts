/**
 * Escena 3D del visor: dibuja un IFC con web-ifc + three.js y lo colorea con geometria.json.
 *
 * geometria.json lo genera el motor (backend/app/motor/geometria.py) junto a cada IFC procesado:
 * dice, por GlobalId, qué se agregó o modificó, qué se eliminó (con su caja) y dónde hay choques.
 * Las cajas vienen en metros y con Z hacia arriba (IFC); three.js usa Y hacia arriba.
 *
 * Si web-ifc no logra leer el IFC, el visor dibuja las cajas de geometria.json como respaldo.
 */
import {
  Box3, Box3Helper, BoxGeometry, BufferAttribute, BufferGeometry, Color, DirectionalLight, DoubleSide,
  EdgesGeometry, Group, HemisphereLight, InterleavedBuffer, InterleavedBufferAttribute, LineBasicMaterial,
  LineSegments, Mesh, MeshLambertMaterial, PerspectiveCamera, Raycaster, Scene, SRGBColorSpace, Sphere,
  Vector2, Vector3, WebGLRenderer, type Material, type Object3D,
} from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { IfcAPI } from 'web-ifc'
import wasmUrl from 'web-ifc/web-ifc.wasm?url'

export type ModoVisor = 'version' | 'cambios'

export interface Camara { posicion: number[]; objetivo: number[] }

/** Lo que se necesita para ver un conflicto: cada versión del modelo y qué objetos mirar. */
export interface EscenaConflicto {
  base: ArrayBuffer | null
  principal: ArrayBuffer
  rama: ArrayBuffer
  ids: string[]
  /** Caja del objeto de la propuesta (o de la principal), para alinear la zona del cruce. */
  referencia: { globalId: string; posicion: number[]; dimensiones: number[] } | null
  zona: number[] | null
}

export type Capa = 'contexto' | 'base' | 'principal' | 'rama' | 'zona'
export type OrigenModelo = 'ifc' | 'cajas'

export interface ElementoGeometria {
  global_id: string
  tipo_ifc: string
  nombre: string | null
  nivel: string | null
  bbox: number[] | null // [min_x, min_y, min_z, max_x, max_y, max_z] en metros, Z arriba
  cambio?: string | null // agregado | modificado (los eliminados van aparte)
  clases?: string[] // movido | redimensionado | datos
  antes_bbox?: number[] | null // dónde estaba antes de moverse o cambiar de tamaño
}

export interface ChoqueGeometria {
  global_id: string
  con: string | null
  regla: string
  severidad: string
  zona: number[] | null // caja de la intersección, mismo formato que bbox
  explicacion: string | null
}

export interface Geometria {
  version: number
  revision_id: string
  unidades: string
  caja: number[] | null
  elementos: ElementoGeometria[]
  eliminados: ElementoGeometria[]
  choques: ChoqueGeometria[]
}

export interface Seleccion {
  globalId: string
  nombre: string | null
  tipo: string | null
  nivel: string | null
  cambio: string | null
  choques: string[]
}

export const COLORES = {
  agregado: '#0f8f84',
  modificado: '#d97706',
  eliminado: '#780026',
  choque: '#a21caf',
  datos: '#ca8a04',
  versionPrincipal: '#2563eb',
  versionRama: '#ea580c',
  anterior: '#6b7280',
  base: '#b9b2b3',
  seleccion: '#006a63',
} as const

type Estado = 'agregado' | 'modificado' | 'datos' | 'choque' | 'base'

/** Caja de geometria.json (IFC, Z arriba) en coordenadas de three.js (Y arriba): (x, y, z) → (x, z, -y). */
function cajaEnEscena(b: number[]) {
  return new Box3(new Vector3(b[0], b[2], -b[4]), new Vector3(b[3], b[5], -b[1]))
}

function esCaja(valor: unknown): valor is number[] {
  return Array.isArray(valor) && valor.length === 6 && valor.every((v) => typeof v === 'number')
}

export class VisorIfc {
  private readonly renderer: WebGLRenderer
  private readonly scene = new Scene()
  private readonly camera = new PerspectiveCamera(45, 1, 0.05, 5000)
  private readonly controls: OrbitControls
  private readonly observador: ResizeObserver
  private readonly rayo = new Raycaster()
  private readonly modelo = new Group() // elementos del IFC (o sus cajas)
  private readonly extras = new Group() // fantasmas de eliminados y marcas de choques
  private readonly porElemento = new Map<string, Object3D[]>()
  private readonly fichas = new Map<string, ElementoGeometria>()
  private readonly choquesDe = new Map<string, string[]>()
  private readonly materiales = new Map<string, MeshLambertMaterial>()
  private readonly desechables = new Set<Material>()
  private resaltado: Box3Helper | null = null
  private modo: ModoVisor = 'version'
  private apuntador = { x: 0, y: 0 }
  private cuadro = 0
  private turno = 0
  private destruido = false
  private readonly capas = new Map<Capa, Object3D[]>()
  private siguiendo = false // evita el eco al sincronizar dos cámaras
  private translucido = false
  alMoverCamara: ((camara: Camara) => void) | null = null

  constructor(
    private readonly host: HTMLElement,
    private readonly alSeleccionar: (seleccion: Seleccion | null) => void,
  ) {
    this.renderer = new WebGLRenderer({ antialias: true, alpha: true })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    this.renderer.setClearColor(0x000000, 0)
    host.appendChild(this.renderer.domElement)

    this.scene.add(new HemisphereLight(0xffffff, 0x8b9b9e, 1.6))
    const sol = new DirectionalLight(0xffffff, 1.8)
    sol.position.set(1, 2, 1.4)
    this.scene.add(sol, this.modelo, this.extras)

    this.controls = new OrbitControls(this.camera, this.renderer.domElement)
    this.controls.addEventListener('change', this.pedirCuadro)
    this.controls.addEventListener('change', this.avisarCamara)
    this.renderer.domElement.addEventListener('pointerdown', this.alPresionar)
    this.renderer.domElement.addEventListener('pointerup', this.alSoltar)

    this.observador = new ResizeObserver(() => this.ajustarTamano())
    this.observador.observe(host)
    this.ajustarTamano()
  }

  /** Dibuja una revisión. Devuelve null si otra carga la reemplazó o el visor se destruyó. */
  async cargar({ ifc, geometria, modo }: {
    ifc: ArrayBuffer | null; geometria: Geometria | null; modo: ModoVisor
  }): Promise<OrigenModelo | null> {
    const turno = ++this.turno
    this.limpiar()
    // Sin geometria.json no se sabe qué cambió: se muestra como una versión, con sus colores.
    this.modo = geometria ? modo : 'version'
    this.indexar(geometria)

    let origen: OrigenModelo = 'cajas'
    if (ifc) {
      try {
        if (!await this.cargarIfc(ifc, turno)) return null
        origen = this.modelo.children.length ? 'ifc' : 'cajas'
      } catch (error) {
        if (this.vigente(turno)) console.warn('web-ifc no pudo leer el IFC; se usan las cajas del motor', error)
        this.vaciar(this.modelo)
        this.porElemento.clear()
      }
    }
    if (!this.vigente(turno)) return null

    if (origen === 'cajas' && geometria) this.dibujarCajas(geometria)
    if (!this.modelo.children.length) throw new Error('El modelo no tiene geometría para mostrar.')
    this.modelo.updateMatrixWorld(true)
    if (geometria && this.modo === 'cambios') {
      this.dibujarExtras(geometria, origen === 'ifc' ? this.calibrar(geometria) : new Vector3())
    }
    this.encuadrar()
    return origen
  }

  /**
   * Superpone las versiones de un conflicto: el resto del modelo en gris tenue, el objeto como
   * estaba en la base, como quedó en la principal (azul) y en la propuesta (naranja).
   */
  async cargarConflicto(escena: EscenaConflicto): Promise<boolean> {
    const turno = ++this.turno
    this.limpiar()
    this.modo = 'version'
    const ids = new Set(escena.ids)
    const capa = (nombre: Capa, color: string, opacidad: number) => (guid: string) => (
      ids.has(guid) ? { capa: nombre, material: this.material('capa-' + nombre, new Color(color), opacidad) } : null
    )
    const principal = capa('principal', COLORES.versionPrincipal, 0.72)
    const contexto = this.material('contexto', new Color(COLORES.base), 0.18)
    if (!await this.cargarIfc(escena.principal, turno,
      (guid) => principal(guid) ?? { capa: 'contexto', material: contexto })) return false
    if (!await this.cargarIfc(escena.rama, turno, capa('rama', COLORES.versionRama, 0.72))) return false
    if (escena.base && !await this.cargarIfc(escena.base, turno, capa('base', COLORES.anterior, 0.3))) return false
    this.modelo.updateMatrixWorld(true)

    const { referencia, zona } = escena
    if (zona && esCaja(zona)) {
      let desplazamiento = new Vector3()
      const dibujado = referencia && (this.capas.get('rama') ?? []).find((o) => o.userData.globalId === referencia.globalId)
      if (referencia && dibujado) {
        const { posicion: p, dimensiones: d } = referencia
        const esperada = cajaEnEscena([...p.map((v, i) => v - d[i] / 2), ...p.map((v, i) => v + d[i] / 2)])
        const real = new Box3()
        for (const objeto of this.capas.get('rama') ?? []) {
          if (objeto.userData.globalId === referencia.globalId) real.expandByObject(objeto)
        }
        desplazamiento = real.getCenter(new Vector3()).sub(esperada.getCenter(new Vector3()))
      }
      const forma = this.caja(zona, desplazamiento)
      const marca = new Mesh(forma, this.material('zona-choque', new Color(COLORES.choque), 0.6))
      marca.renderOrder = 2
      this.extras.add(marca)
      this.capas.set('zona', [marca, this.bordes(forma, COLORES.choque, true)])
    }
    this.encuadrar()
    this.enfocar(escena.ids, false)
    return true
  }

  /** Vuelve translúcido lo que no cambió, para ver a través del edificio. */
  verTranslucido(valor: boolean) {
    this.translucido = valor
    for (const [clave, material] of this.materiales) this.ajustarOpacidad(clave, material)
    this.pedirCuadro()
  }

  private ajustarOpacidad(clave: string, material: MeshLambertMaterial) {
    // los colores de cambios y cruces se quedan sólidos
    if (!/^(ifc-|version-base$|base$|contexto$)/.test(clave)) return
    const original = material.userData.opacidad as number
    material.opacity = this.translucido ? Math.min(original, clave === 'base' ? 0.14 : 0.36) : original
    material.transparent = material.opacity < 0.99
    material.depthWrite = !material.transparent
    material.needsUpdate = true
  }

  mostrarCapa(nombre: Capa, visible: boolean) {
    for (const objeto of this.capas.get(nombre) ?? []) objeto.visible = visible
    this.pedirCuadro()
  }

  /** Acerca la cámara a uno o varios elementos y resalta el primero. */
  enfocar(ids: string[], resaltar = true) {
    const buscados = new Set(ids)
    const caja = new Box3()
    for (const objeto of [...this.modelo.children, ...this.extras.children]) {
      if (buscados.has(objeto.userData.globalId as string)) caja.expandByObject(objeto)
    }
    if (caja.isEmpty()) return
    if (resaltar) this.seleccionar(ids[0])
    this.apuntar(caja, 2.4)
  }

  aplicarCamara({ posicion, objetivo }: Camara) {
    this.siguiendo = true
    this.camera.position.fromArray(posicion)
    this.controls.target.fromArray(objetivo)
    this.controls.update()
    this.siguiendo = false
    this.pedirCuadro()
  }

  private apuntar(caja: Box3, holgura: number) {
    const centro = caja.getCenter(new Vector3())
    const radio = Math.max(caja.getBoundingSphere(new Sphere()).radius, 0.5)
    const distancia = radio / Math.sin((this.camera.fov * Math.PI) / 360) * holgura
    this.camera.position.copy(centro).addScaledVector(new Vector3(1, 0.75, 1).normalize(), distancia)
    this.controls.target.copy(centro)
    this.controls.update()
    this.pedirCuadro()
  }

  private readonly avisarCamara = () => {
    if (this.siguiendo) return
    this.alMoverCamara?.({
      posicion: this.camera.position.toArray(), objetivo: this.controls.target.toArray(),
    })
  }

  encuadrar() {
    const caja = new Box3().setFromObject(this.modelo).union(new Box3().setFromObject(this.extras))
    if (caja.isEmpty()) return
    const centro = caja.getCenter(new Vector3())
    const radio = Math.max(caja.getBoundingSphere(new Sphere()).radius, 0.5)
    const distancia = radio / Math.sin((this.camera.fov * Math.PI) / 360) * 1.05
    this.camera.position.copy(centro).addScaledVector(new Vector3(1, 0.75, 1).normalize(), distancia)
    this.camera.near = Math.max(distancia / 1000, 0.01)
    this.camera.far = distancia * 20
    this.camera.updateProjectionMatrix()
    this.controls.target.copy(centro)
    this.controls.update()
    this.pedirCuadro()
  }

  destruir() {
    this.destruido = true
    this.turno++
    cancelAnimationFrame(this.cuadro)
    this.observador.disconnect()
    this.controls.removeEventListener('change', this.pedirCuadro)
    this.controls.removeEventListener('change', this.avisarCamara)
    this.controls.dispose()
    this.renderer.domElement.removeEventListener('pointerdown', this.alPresionar)
    this.renderer.domElement.removeEventListener('pointerup', this.alSoltar)
    this.limpiar()
    this.renderer.dispose()
    this.renderer.forceContextLoss()
    this.renderer.domElement.remove()
  }

  private vigente(turno: number) {
    return !this.destruido && turno === this.turno
  }

  private async cargarIfc(
    ifc: ArrayBuffer, turno: number,
    elegir?: (guid: string) => { capa: Capa; material: Material } | null,
  ) {
    const api = new IfcAPI()
    // Un solo hilo: la versión multihilo exige cabeceras COOP/COEP en el servidor.
    await api.Init((ruta) => (ruta.endsWith('.wasm') ? wasmUrl : ruta), true)
    if (!this.vigente(turno)) {
      api.Dispose()
      return false
    }
    const id = api.OpenModel(new Uint8Array(ifc), { COORDINATE_TO_ORIGIN: false })
    try {
      api.StreamAllMeshes(id, (malla) => {
        const guid = String(api.GetGuidFromExpressId(id, malla.expressID) ?? malla.expressID)
        const elegido = elegir?.(guid)
        if (elegir && !elegido) return
        const colocadas = malla.geometries
        for (let i = 0; i < colocadas.size(); i++) {
          const colocada = colocadas.get(i)
          const geometria = api.GetGeometry(id, colocada.geometryExpressID)
          const forma = this.formaDesdeIfc(
            api.GetVertexArray(geometria.GetVertexData(), geometria.GetVertexDataSize()),
            api.GetIndexArray(geometria.GetIndexData(), geometria.GetIndexDataSize()),
          )
          geometria.delete()
          if (!forma) continue
          const { x, y, z, w } = colocada.color
          const objeto = new Mesh(forma, elegido?.material
            ?? this.materialDe(guid, new Color().setRGB(x, y, z, SRGBColorSpace), w))
          if (elegido) this.capas.set(elegido.capa, [...(this.capas.get(elegido.capa) ?? []), objeto])
          objeto.matrixAutoUpdate = false
          objeto.matrix.fromArray(colocada.flatTransformation)
          this.agregar(guid, objeto)
        }
      })
    } finally {
      api.CloseModel(id)
      api.Dispose()
    }
    return true
  }

  /** web-ifc entrega vértices intercalados: x, y, z, nx, ny, nz. Se copian fuera de su memoria. */
  private formaDesdeIfc(vertices: Float32Array, indices: Uint32Array) {
    if (!vertices.length || !indices.length) return null
    const intercalado = new InterleavedBuffer(new Float32Array(vertices), 6)
    const forma = new BufferGeometry()
    forma.setAttribute('position', new InterleavedBufferAttribute(intercalado, 3, 0))
    forma.setAttribute('normal', new InterleavedBufferAttribute(intercalado, 3, 3))
    forma.setIndex(new BufferAttribute(new Uint32Array(indices), 1))
    return forma
  }

  private indexar(geometria: Geometria | null) {
    if (!geometria) return
    for (const ficha of geometria.elementos) this.fichas.set(ficha.global_id, ficha)
    for (const ficha of geometria.eliminados) this.fichas.set(ficha.global_id, { ...ficha, cambio: 'eliminado' })
    for (const choque of geometria.choques) {
      const texto = choque.explicacion || 'Choque detectado por el motor.'
      for (const guid of [choque.global_id, choque.con]) {
        if (guid) this.choquesDe.set(guid, [...(this.choquesDe.get(guid) ?? []), texto])
      }
    }
  }

  private estadoDe(guid: string): Estado {
    if (this.choquesDe.has(guid)) return 'choque'
    const ficha = this.fichas.get(guid)
    const cambio = ficha?.cambio
    if (cambio === 'modificado' && ficha?.clases?.join() === 'datos') return 'datos'
    return cambio === 'agregado' || cambio === 'modificado' ? cambio : 'base'
  }

  /** En una versión se respetan los colores del IFC; en una propuesta, el color dice qué cambió. */
  private materialDe(guid: string, colorIfc: Color | null, opacidadIfc = 1) {
    if (this.modo === 'version') {
      if (!colorIfc) return this.material('version-base', new Color(COLORES.base), 1)
      return this.material('ifc-' + colorIfc.getHexString() + '-' + opacidadIfc.toFixed(2), colorIfc, opacidadIfc)
    }
    const estado = this.estadoDe(guid)
    return this.material(estado, new Color(COLORES[estado]), estado === 'base' ? 0.32 : 1)
  }

  private material(clave: string, color: Color, opacidad: number) {
    let material = this.materiales.get(clave)
    if (!material) {
      const transparente = opacidad < 0.99
      material = new MeshLambertMaterial({
        color, side: DoubleSide, transparent: transparente, opacity: opacidad, depthWrite: !transparente,
      })
      material.userData.opacidad = opacidad
      this.ajustarOpacidad(clave, material)
      this.materiales.set(clave, material)
    }
    return material
  }

  private agregar(guid: string, objeto: Object3D, grupo = this.modelo) {
    objeto.userData.globalId = guid
    grupo.add(objeto)
    if (grupo === this.modelo) this.porElemento.set(guid, [...(this.porElemento.get(guid) ?? []), objeto])
  }

  private caja(b: number[], desplazamiento = new Vector3()) {
    const caja = cajaEnEscena(b)
    caja.min.add(desplazamiento)
    caja.max.add(desplazamiento)
    const tamano = caja.getSize(new Vector3()).max(new Vector3(0.02, 0.02, 0.02))
    const centro = caja.getCenter(new Vector3())
    const forma = new BoxGeometry(tamano.x, tamano.y, tamano.z)
    forma.translate(centro.x, centro.y, centro.z)
    return forma
  }

  /** Respaldo: cada elemento como su caja envolvente. */
  private dibujarCajas(geometria: Geometria) {
    for (const ficha of geometria.elementos) {
      if (esCaja(ficha.bbox)) this.agregar(ficha.global_id, new Mesh(this.caja(ficha.bbox), this.materialDe(ficha.global_id, null)))
    }
  }

  /**
   * web-ifc puede mover el modelo (por ejemplo, si el IFC está lejos del origen). Se compara un
   * elemento dibujado con su caja del motor para alinear fantasmas y choques con el modelo.
   */
  private calibrar(geometria: Geometria) {
    for (const ficha of geometria.elementos) {
      const objetos = this.porElemento.get(ficha.global_id)
      if (!objetos || !esCaja(ficha.bbox)) continue
      const dibujada = new Box3()
      for (const objeto of objetos) dibujada.expandByObject(objeto)
      return dibujada.getCenter(new Vector3()).sub(cajaEnEscena(ficha.bbox).getCenter(new Vector3()))
    }
    return new Vector3()
  }

  private dibujarExtras(geometria: Geometria, desplazamiento: Vector3) {
    for (const ficha of geometria.eliminados) {
      if (!esCaja(ficha.bbox)) continue
      const forma = this.caja(ficha.bbox, desplazamiento)
      const fantasma = new Mesh(forma, this.material('eliminado', new Color(COLORES.eliminado), 0.14))
      this.agregar(ficha.global_id, fantasma, this.extras)
      this.bordes(forma, COLORES.eliminado, false)
    }
    // Silueta de donde estaba lo que se movió o cambió de tamaño
    for (const ficha of geometria.elementos) {
      if (!esCaja(ficha.antes_bbox)) continue
      this.bordes(this.caja(ficha.antes_bbox, desplazamiento), COLORES.anterior, true)
    }
    for (const choque of geometria.choques) {
      if (!esCaja(choque.zona)) continue
      const forma = this.caja(choque.zona, desplazamiento)
      const marca = new Mesh(forma, this.material('zona-choque', new Color(COLORES.choque), 0.45))
      marca.renderOrder = 2
      this.agregar(choque.global_id, marca, this.extras)
      this.bordes(forma, COLORES.choque, true)
    }
  }

  private bordes(forma: BufferGeometry, color: string, siempreVisible: boolean) {
    const material = new LineBasicMaterial({ color, depthTest: !siempreVisible, transparent: siempreVisible })
    this.desechables.add(material)
    const lineas = new LineSegments(new EdgesGeometry(forma), material)
    lineas.renderOrder = 3
    this.extras.add(lineas)
    return lineas
  }

  private seleccionar(guid: string | null) {
    if (this.resaltado) {
      this.scene.remove(this.resaltado)
      this.resaltado.dispose()
      this.resaltado = null
    }
    if (guid) {
      const caja = new Box3()
      for (const objeto of [...this.modelo.children, ...this.extras.children]) {
        if (objeto.userData.globalId === guid) caja.expandByObject(objeto)
      }
      if (!caja.isEmpty()) {
        this.resaltado = new Box3Helper(caja, new Color(COLORES.seleccion))
        ;(this.resaltado.material as LineBasicMaterial).depthTest = false
        this.resaltado.renderOrder = 10
        this.scene.add(this.resaltado)
      }
      const ficha = this.fichas.get(guid)
      const cambios = this.modo === 'cambios'
      this.alSeleccionar({
        globalId: guid,
        nombre: ficha?.nombre ?? null,
        tipo: ficha?.tipo_ifc ?? null,
        nivel: ficha?.nivel ?? null,
        cambio: cambios ? ficha?.cambio ?? null : null,
        choques: cambios ? this.choquesDe.get(guid) ?? [] : [],
      })
    } else {
      this.alSeleccionar(null)
    }
    this.pedirCuadro()
  }

  private readonly alPresionar = (evento: PointerEvent) => {
    this.apuntador = { x: evento.clientX, y: evento.clientY }
  }

  /** Un clic (sin arrastrar) selecciona el elemento bajo el cursor. */
  private readonly alSoltar = (evento: PointerEvent) => {
    if (Math.hypot(evento.clientX - this.apuntador.x, evento.clientY - this.apuntador.y) > 4) return
    const marco = this.renderer.domElement.getBoundingClientRect()
    const punto = new Vector2(
      ((evento.clientX - marco.left) / marco.width) * 2 - 1,
      -((evento.clientY - marco.top) / marco.height) * 2 + 1,
    )
    this.rayo.setFromCamera(punto, this.camera)
    const golpe = this.rayo.intersectObjects([this.extras, this.modelo], true)
      .find((item) => item.object instanceof Mesh && typeof item.object.userData.globalId === 'string')
    this.seleccionar(golpe ? golpe.object.userData.globalId as string : null)
  }

  private readonly pedirCuadro = () => {
    if (this.cuadro || this.destruido) return
    this.cuadro = requestAnimationFrame(() => {
      this.cuadro = 0
      this.renderer.render(this.scene, this.camera)
    })
  }

  private ajustarTamano() {
    const { clientWidth: ancho, clientHeight: alto } = this.host
    if (!ancho || !alto) return
    this.renderer.setSize(ancho, alto, false)
    this.camera.aspect = ancho / alto
    this.camera.updateProjectionMatrix()
    this.pedirCuadro()
  }

  private vaciar(grupo: Group) {
    grupo.traverse((objeto) => {
      if (objeto instanceof Mesh || objeto instanceof LineSegments) objeto.geometry.dispose()
    })
    grupo.clear()
  }

  private limpiar() {
    this.seleccionar(null)
    this.vaciar(this.modelo)
    this.vaciar(this.extras)
    this.porElemento.clear()
    this.fichas.clear()
    this.choquesDe.clear()
    this.capas.clear()
    for (const material of [...this.materiales.values(), ...this.desechables]) material.dispose()
    this.materiales.clear()
    this.desechables.clear()
  }
}
