const vscode = require("vscode");
exports.activate = (context) => {
  for (const route of ["overview", "audit", "environment"]) {
    context.subscriptions.push(
      vscode.commands.registerCommand("aftercode." + route, () => {
        const port = vscode.workspace
          .getConfiguration("aftercode")
          .get("port", 8765);
        if (!Number.isInteger(port) || port < 1 || port > 65535)
          return vscode.window.showErrorMessage("Invalid AfterCode port.");
        return vscode.env.openExternal(
          vscode.Uri.parse("http://127.0.0.1:" + port + "/#/" + route),
        );
      }),
    );
  }
};
