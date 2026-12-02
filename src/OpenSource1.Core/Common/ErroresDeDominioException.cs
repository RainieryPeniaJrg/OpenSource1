/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Common;

/// <summary>
/// Válvula de escape para capas que no pueden devolver Result (constructores, factories de
/// value objects, validación dentro de una query ya en vuelo). El manejador global la
/// traduce a 400 con los errores por campo, en vez del 500 desnudo que produce hoy
/// cualquier ArgumentException del dominio.
/// </summary>
public sealed class ErroresDeDominioException : Exception
{
    public ErroresDeDominioException(IReadOnlyList<Error> errores)
        : base(string.Join("; ", errores.Select(e => e.Mensaje)))
    {
        if (errores.Count == 0)
        {
            throw new ArgumentException("Se requiere al menos un error.", nameof(errores));
        }

        Errores = errores;
    }

    public ErroresDeDominioException(Error error) : this([error]) { }

    public IReadOnlyList<Error> Errores { get; }
}
