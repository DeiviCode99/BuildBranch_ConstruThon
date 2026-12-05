"""Genera el IFC fusionado: parte de la versión principal y le aplica objeto por objeto.

Cada operación dice de dónde sale un GlobalId: "rama", "base" o None (eliminarlo).
Todo lo que no aparece en las operaciones queda como está en la principal, así que
fusionar nunca borra por accidente lo que ya se había aprobado.

Al reemplazar un objeto se conserva su GlobalId y se traen: atributos, posición,
geometría, estilos, propiedades, tipo, material, nivel y vanos.

IfcOpenShell se importa dentro de las funciones (igual que en lector.py).
"""

from typing import Any

PROPIOS_DEL_ARCHIVO = {"GlobalId", "OwnerHistory"}


class FusionNoPosible(ValueError):
    """Los archivos no se pueden combinar; el mensaje es para personas."""


def _abrir(contenido: bytes):
    import ifcopenshell

    try:
        modelo = ifcopenshell.file.from_string(contenido.decode("utf-8", errors="replace"))
        modelo.by_type("IfcElement")
    except Exception as error:
        raise FusionNoPosible("Uno de los archivos no es un IFC válido.") from error
    return modelo


def _por_guid(modelo, global_id: str):
    try:
        return modelo.by_guid(global_id)
    except RuntimeError:
        return None


def _es_entidad(valor: Any) -> bool:
    import ifcopenshell

    return isinstance(valor, ifcopenshell.entity_instance)


class _Copiador:
    """Copia entidades de un IFC a otro reutilizando contextos y materiales del destino."""

    def __init__(self, origen, destino):
        self.origen, self.destino = origen, destino
        self.hechas: dict[int, Any] = {}
        self._reutilizar_contextos()
        self._reutilizar_materiales()
        historias = destino.by_type("IfcOwnerHistory")
        for historia in origen.by_type("IfcOwnerHistory"):
            self.hechas[historia.id()] = historias[0] if historias else None

    def _reutilizar_contextos(self) -> None:
        def clave(c):
            return (
                c.is_a(),
                getattr(c, "ContextIdentifier", None),
                getattr(c, "ContextType", None),
                getattr(c, "TargetView", None),
            )

        propios = self.destino.by_type("IfcGeometricRepresentationContext")
        if not propios:
            raise FusionNoPosible("La versión principal no tiene contexto geométrico.")
        por_clave = {clave(c): c for c in propios}
        for contexto in self.origen.by_type("IfcGeometricRepresentationContext"):
            self.hechas[contexto.id()] = por_clave.get(clave(contexto), propios[0])

    def _reutilizar_materiales(self) -> None:
        propios = {m.Name: m for m in self.destino.by_type("IfcMaterial")}
        for material in self.origen.by_type("IfcMaterial"):
            if material.Name in propios:
                self.hechas[material.id()] = propios[material.Name]

    def copiar(self, valor: Any) -> Any:
        if isinstance(valor, list | tuple):
            return [self.copiar(v) for v in valor]
        if not _es_entidad(valor):
            return valor
        if valor.id() == 0:  # valor con tipo dentro de un SELECT (IfcLabel, IfcInteger...)
            return self.destino.create_entity(valor.is_a(), valor.wrappedValue)
        if valor.id() in self.hechas:
            return self.hechas[valor.id()]

        nueva = self.destino.create_entity(valor.is_a())
        self.hechas[valor.id()] = nueva
        for indice in range(len(valor)):
            atributo = valor[indice]
            if atributo is not None:
                nueva[indice] = self.copiar(atributo)
        if nueva.is_a("IfcRoot") and self._guid_repetido(nueva):
            nueva.GlobalId = _guid_nuevo()
        if valor.is_a("IfcRepresentationItem"):
            self._copiar_estilos(valor)
        return nueva

    def _guid_repetido(self, entidad) -> bool:
        otra = _por_guid(self.destino, entidad.GlobalId)
        return otra is not None and otra != entidad

    def _copiar_estilos(self, item) -> None:
        for inverso in self.origen.get_inverse(item):
            if inverso.is_a("IfcStyledItem") and inverso.Item == item:
                self.copiar(inverso)


def _guid_nuevo() -> str:
    import ifcopenshell.guid

    return ifcopenshell.guid.new()


def _soltar(modelo, entidad, clase_rel: str, atributo: str) -> None:
    """Saca la entidad de las relaciones de una clase; borra las que queden vacías."""
    for rel in list(modelo.by_type(clase_rel)):
        relacionados = getattr(rel, atributo)
        if entidad not in relacionados:
            continue
        restantes = [r for r in relacionados if r != entidad]
        if restantes:
            setattr(rel, atributo, restantes)
        else:
            modelo.remove(rel)


def _sumar(modelo, clase_rel: str, atributo_uno: str, uno, atributo_varios: str, entidad) -> None:
    """Agrega la entidad a la relación que ya apunta a `uno`, o crea una."""
    for rel in modelo.by_type(clase_rel):
        if getattr(rel, atributo_uno) == uno:
            setattr(rel, atributo_varios, [*getattr(rel, atributo_varios), entidad])
            return
    modelo.create_entity(
        clase_rel, GlobalId=_guid_nuevo(), **{atributo_uno: uno, atributo_varios: [entidad]}
    )


def _equivalente(modelo, entidad):
    """El mismo contenedor espacial en el destino: por GlobalId o por clase y nombre."""
    igual = _por_guid(modelo, entidad.GlobalId)
    if igual is not None:
        return igual
    return next((e for e in modelo.by_type(entidad.is_a()) if e.Name == entidad.Name), None)


def _copiar_atributos(copiador: _Copiador, origen, destino) -> None:
    for indice in range(len(origen)):
        if origen.attribute_name(indice) in PROPIOS_DEL_ARCHIVO:
            continue
        valor = origen[indice]
        destino[indice] = None if valor is None else copiador.copiar(valor)


def _propiedades(copiador: _Copiador, origen, destino) -> None:
    modelo = copiador.destino
    _soltar(modelo, destino, "IfcRelDefinesByProperties", "RelatedObjects")
    for rel in getattr(origen, "IsDefinedBy", None) or []:
        if not rel.is_a("IfcRelDefinesByProperties"):
            continue
        modelo.create_entity(
            "IfcRelDefinesByProperties",
            GlobalId=_guid_nuevo(),
            RelatedObjects=[destino],
            RelatingPropertyDefinition=copiador.copiar(rel.RelatingPropertyDefinition),
        )


def _tipo(copiador: _Copiador, origen, destino) -> None:
    import ifcopenshell.util.element as util

    modelo = copiador.destino
    _soltar(modelo, destino, "IfcRelDefinesByType", "RelatedObjects")
    tipo = util.get_type(origen)
    if tipo is None or tipo == origen:
        return
    propio = _por_guid(modelo, tipo.GlobalId)
    # Si el tipo cambió en el origen, se trae una copia: reutilizar el viejo perdería el cambio.
    if propio is None or _sin_ids(util.get_psets(propio)) != _sin_ids(util.get_psets(tipo)):
        propio = copiador.copiar(tipo)
    _sumar(modelo, "IfcRelDefinesByType", "RelatingType", propio, "RelatedObjects", destino)


def _sin_ids(valor: Any) -> Any:
    if isinstance(valor, dict):
        return {k: _sin_ids(v) for k, v in valor.items() if k != "id"}
    return valor


def _material(copiador: _Copiador, origen, destino) -> None:
    import ifcopenshell.util.element as util

    modelo = copiador.destino
    _soltar(modelo, destino, "IfcRelAssociatesMaterial", "RelatedObjects")
    material = util.get_material(origen, should_inherit=False)
    if material is None:
        return
    _sumar(
        modelo,
        "IfcRelAssociatesMaterial",
        "RelatingMaterial",
        copiador.copiar(material),
        "RelatedObjects",
        destino,
    )


def _ubicacion(copiador: _Copiador, origen, destino) -> None:
    modelo = copiador.destino
    _soltar(modelo, destino, "IfcRelContainedInSpatialStructure", "RelatedElements")
    _soltar(modelo, destino, "IfcRelAggregates", "RelatedObjects")
    for rel in getattr(origen, "ContainedInStructure", None) or []:
        contenedor = _equivalente(modelo, rel.RelatingStructure)
        if contenedor is None:
            contenedor = copiador.copiar(rel.RelatingStructure)
        _sumar(
            modelo,
            "IfcRelContainedInSpatialStructure",
            "RelatingStructure",
            contenedor,
            "RelatedElements",
            destino,
        )
    for rel in getattr(origen, "Decomposes", None) or []:
        padre = _por_guid(modelo, rel.RelatingObject.GlobalId)
        if padre is not None:
            _sumar(
                modelo, "IfcRelAggregates", "RelatingObject", padre, "RelatedObjects", destino
            )


def _quitar_producto(modelo, producto) -> None:
    import ifcopenshell.api.root

    ifcopenshell.api.root.remove_product(modelo, product=producto)


def _traer_vano(copiador: _Copiador, vano, anfitrion) -> Any:
    """Copia un vano y lo abre en `anfitrion`. Devuelve el vano del destino."""
    modelo = copiador.destino
    propio = _por_guid(modelo, vano.GlobalId)
    if propio is not None:
        return propio
    nuevo = modelo.create_entity(vano.is_a(), GlobalId=vano.GlobalId)
    _copiar_atributos(copiador, vano, nuevo)
    modelo.create_entity(
        "IfcRelVoidsElement",
        GlobalId=_guid_nuevo(),
        RelatingBuildingElement=anfitrion,
        RelatedOpeningElement=nuevo,
    )
    return nuevo


def _llenar(modelo, vano, relleno) -> None:
    for rel in modelo.by_type("IfcRelFillsElement"):
        if rel.RelatedBuildingElement == relleno:
            return
    modelo.create_entity(
        "IfcRelFillsElement",
        GlobalId=_guid_nuevo(),
        RelatingOpeningElement=vano,
        RelatedBuildingElement=relleno,
    )


def _vanos(copiador: _Copiador, origen, destino) -> None:
    modelo = copiador.destino
    # Los vanos del objeto pasan a ser los del origen.
    for rel in list(getattr(destino, "HasOpenings", None) or []):
        _quitar_producto(modelo, rel.RelatedOpeningElement)
    for rel in getattr(origen, "HasOpenings", None) or []:
        vano = rel.RelatedOpeningElement
        propio = _traer_vano(copiador, vano, destino)
        for relleno in getattr(vano, "HasFillings", None) or []:
            ventana = _por_guid(modelo, relleno.RelatedBuildingElement.GlobalId)
            if ventana is not None:
                _llenar(modelo, propio, ventana)
    # Y si el objeto es una puerta o ventana, se abre su hueco en el muro que la recibe.
    for rel in getattr(origen, "FillsVoids", None) or []:
        vano = rel.RelatingOpeningElement
        for abre in getattr(vano, "VoidsElements", None) or []:
            anfitrion = _por_guid(modelo, abre.RelatingBuildingElement.GlobalId)
            if anfitrion is not None:
                _llenar(modelo, _traer_vano(copiador, vano, anfitrion), destino)


def _traer(copiador: _Copiador, global_id: str) -> None:
    origen = _por_guid(copiador.origen, global_id)
    if origen is None:
        raise FusionNoPosible(f"El objeto {global_id} no está en el archivo de origen.")
    modelo = copiador.destino
    destino = _por_guid(modelo, global_id)
    if destino is not None and destino.is_a() != origen.is_a():
        _quitar_producto(modelo, destino)
        destino = None
    if destino is None:
        destino = modelo.create_entity(origen.is_a(), GlobalId=global_id)

    _copiar_atributos(copiador, origen, destino)
    _propiedades(copiador, origen, destino)
    _tipo(copiador, origen, destino)
    _material(copiador, origen, destino)
    _ubicacion(copiador, origen, destino)
    _vanos(copiador, origen, destino)


def _comprobar_compatibles(principal, otro) -> None:
    import ifcopenshell.util.unit

    if principal.schema != otro.schema:
        raise FusionNoPosible(
            f"Los archivos usan esquemas IFC distintos ({principal.schema} y {otro.schema}). "
            "Exporta la propuesta con el mismo esquema de la versión principal."
        )
    escalas = [ifcopenshell.util.unit.calculate_unit_scale(m) for m in (principal, otro)]
    if abs(escalas[0] - escalas[1]) > 1e-9:
        raise FusionNoPosible(
            "Los archivos usan unidades distintas. "
            "Exporta la propuesta con las unidades de la versión principal."
        )


def fusionar(
    principal: bytes, fuentes: dict[str, bytes], operaciones: dict[str, str | None]
) -> bytes:
    """Devuelve el IFC que resulta de aplicar las operaciones sobre la versión principal."""
    destino = _abrir(principal)
    usadas = {fuente for fuente in operaciones.values() if fuente}
    copiadores = {}
    for nombre in sorted(usadas):
        origen = _abrir(fuentes[nombre])
        _comprobar_compatibles(destino, origen)
        copiadores[nombre] = _Copiador(origen, destino)

    for global_id, fuente in sorted(operaciones.items()):
        if fuente is None:
            producto = _por_guid(destino, global_id)
            if producto is not None:
                _quitar_producto(destino, producto)

    def es_relleno(par) -> bool:  # puertas y ventanas van después de sus muros
        elemento = _por_guid(copiadores[par[1]].origen, par[0])
        return bool(getattr(elemento, "FillsVoids", None))

    traer = [(g, f) for g, f in sorted(operaciones.items()) if f]
    for global_id, fuente in sorted(traer, key=es_relleno):
        _traer(copiadores[fuente], global_id)

    return destino.to_string().encode("utf-8")
