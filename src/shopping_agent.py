from contextlib import closing
import os
import sqlite3
from typing import Annotated

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_groq import ChatGroq

from src.setup_db import DB_PATH, create_database


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@tool
def search_products(
    query: Annotated[str, "Product name, type, or descriptive keywords to search for"],
    max_price: Annotated[float | None, "Maximum product price in dollars, if specified"] = None,
    min_rating: Annotated[float | None, "Minimum average review rating, if specified"] = None,
    organic_only: Annotated[bool, "Whether to only include organic products"] = False,
) -> list[dict]:
    """Search the product catalog and return matching products with their average rating."""
    with closing(_connect()) as connection:
        def find_matches(include_description: bool) -> list[sqlite3.Row]:
            conditions = []
            parameters: list[object] = []
            for word in query.split():
                term = f"%{word}%"
                fields = "p.name LIKE ? OR p.category LIKE ?"
                parameters.extend((term, term))
                if include_description:
                    fields += " OR p.description LIKE ?"
                    parameters.append(term)
                conditions.append(f"({fields})")
            if max_price is not None:
                conditions.append("p.price <= ?")
                parameters.append(max_price)
            if organic_only:
                conditions.append("p.is_organic = 1")
            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
            having_clause = (
                "HAVING COALESCE(AVG(r.rating), 0) >= ?" if min_rating is not None else ""
            )
            if min_rating is not None:
                parameters.append(min_rating)

            sql = f"""
                SELECT p.id, p.name, p.category, p.price, p.description, p.is_organic,
                       COALESCE(ROUND(AVG(r.rating), 2), 0) AS average_rating,
                       COUNT(r.id) AS review_count
                FROM products AS p
                LEFT JOIN reviews AS r ON r.product_id = p.id
                {where_clause}
                GROUP BY p.id
                {having_clause}
                ORDER BY average_rating DESC, p.price ASC
                LIMIT 20
            """
            return connection.execute(sql, parameters).fetchall()

        rows = find_matches(include_description=False)
        if not rows and query.strip():
            rows = find_matches(include_description=True)
    return [dict(row) for row in rows]


@tool
def place_order(product_id: Annotated[int, "ID of the exact product the user asked to order"]) -> dict:
    """Insert one order for a catalog product and return its confirmation details."""
    with closing(_connect()) as connection:
        product = connection.execute(
            "SELECT id, name, price FROM products WHERE id = ?",
            (product_id,),
        ).fetchone()
        if product is None:
            return {"success": False, "message": f"No product exists with ID {product_id}."}

        cursor = connection.execute(
            "INSERT INTO orders (product_id, product_name, price) VALUES (?, ?, ?)",
            (product["id"], product["name"], product["price"]),
        )
        connection.commit()
        order_id = cursor.lastrowid
    return {
        "success": True,
        "order_id": order_id,
        "product_id": product["id"],
        "product_name": product["name"],
        "price": product["price"],
    }


SYSTEM_PROMPT = """You are a helpful shopping assistant for a small grocery store.
Use search_products for catalog questions. Convert the user's request into the
most relevant search keywords and pass every stated price, rating, and organic
constraint to the tool. Do not claim products meet a constraint unless the
tool's results show that they do.

Only place an order when the user explicitly asks to buy or order a product.
Before ordering, identify the exact product from search results or ask the user
to clarify if more than one product could match. Call place_order only with the
product ID belonging to that exact catalog item. Never invent product IDs or
claim an order succeeded unless the tool confirms it. Orders are single-item
prototype records; do not imply payment or shipping has been arranged.
"""


def create_shopping_agent():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set. Add it to your environment or .env file.")

    model = ChatGroq(
        model="openai/gpt-oss-120b",
        temperature=0,
        api_key=api_key,
    )
    return create_agent(
        model=model,
        tools=[search_products, place_order],
        system_prompt=SYSTEM_PROMPT,
    )


def initialize_database() -> None:
    create_database()
