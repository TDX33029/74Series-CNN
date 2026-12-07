/* Patch for Icarus Verilog 12 built with bison 3.0.4 / flex 2.5.37.
 *
 * compiler.h declares `extern int lexor_keyword_mask;` and main.cc / lexor.lex
 * assign to it, but the only *definition* upstream lives in the %{ %} prologue
 * of parse.y -- which this bison version does not emit into parse.cc.
 * Result: `iverilog` fails to link with "undefined reference to
 * `lexor_keyword_mask'".  Provide the definition here.
 */
#include "compiler.h"

int lexor_keyword_mask = 0;
