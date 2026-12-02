/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Enums;

/// <summary>
/// Rol de una cuenta contable dentro del plan de cuentas. Solo las cuentas <see cref="Posteo"/>
/// reciben movimientos; las demás son de agrupación/presentación (Fase 5, Task 5.2). Se guarda
/// como <c>smallint</c>.
/// </summary>
public enum TipoCuentaContable : short
{
    Posteo = 1,
    Encabezado = 2,
    Total = 3,
    InicioTotal = 4,
    FinTotal = 5
}
