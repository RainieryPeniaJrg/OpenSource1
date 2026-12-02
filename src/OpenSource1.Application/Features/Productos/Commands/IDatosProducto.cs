/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.Productos.Commands;

/// <summary>
/// Datos editables de un producto, comunes a Create y Update (en Update, ya resueltos contra los valores
/// guardados). Excluye a propósito <c>CostoUnitario</c> y <c>CostoAjustado</c>: los mantiene el sistema
/// (rutina de costeo de la Fase 3) y el cliente HTTP nunca los fija.
/// </summary>
public interface IDatosProducto
{
    string Codigo { get; }
    string Nombre { get; }
    decimal PrecioVenta { get; }
    MetodoCosteo MetodoCosteo { get; }
    decimal CostoEstandar { get; }
    BloqueoProducto Bloqueado { get; }
    string? ImagePath { get; }
}
